#!/usr/bin/env python3
"""Dispatch, watch, and download the repository's guarded reliability-study workflow.

Requires GitHub CLI (gh) authenticated locally with Actions write access. This script
never reads, sets, or bypasses the repository's parent/guardian EULA approval variable.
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
WORKFLOW = "reliability-study.yml"
SCENARIOS = ("tick-sprint", "entity-ai", "redstone-clock", "chunk-generation")


def parse_tick_counts(value):
    try:
        values = sorted({int(part.strip()) for part in value.split(",") if part.strip()})
    except ValueError as exc:
        raise argparse.ArgumentTypeError("Tick counts must be comma-separated positive integers.") from exc
    if len(values) < 2 or any(item <= 0 for item in values):
        raise argparse.ArgumentTypeError("Provide at least two distinct positive tick counts.")
    return values


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=REPO)
    parser.add_argument("--ref", default="main")
    parser.add_argument("--campaign", choices=("lithium-vs-gluon", "suite-vs-gluon"), default="lithium-vs-gluon")
    parser.add_argument("--scenario", choices=SCENARIOS, default="tick-sprint")
    parser.add_argument("--tick-counts", type=parse_tick_counts, default=parse_tick_counts("10000,25000,50000"))
    parser.add_argument("--repetitions", type=int, default=12)
    parser.add_argument("--seed", type=int, default=20261228)
    parser.add_argument("--world-seed", default="20261228")
    parser.add_argument("--output-dir", type=Path, default=Path("benchmark-artifacts/reliability-study"))
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    parser.add_argument("--dispatch-timeout-seconds", type=int, default=180)
    parser.add_argument("--dispatch-only", action="store_true", help="Dispatch and identify the run, but do not wait or download artifacts.")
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
        raise RuntimeError(f"GitHub CLI returned invalid JSON for: {' '.join(args)}") from exc


def list_runs(repo, ref):
    return gh_json([
        "run", "list", "--repo", repo, "--workflow", WORKFLOW,
        "--branch", ref, "--event", "workflow_dispatch", "--limit", "50",
        "--json", "databaseId,createdAt,status,conclusion,headBranch,headSha,displayTitle",
    ])


def dispatch_command(args):
    return [
        "workflow", "run", WORKFLOW, "--repo", args.repo, "--ref", args.ref,
        "--field", f"campaign={args.campaign}",
        "--field", f"scenario={args.scenario}",
        "--field", "tick_counts=" + ",".join(map(str, args.tick_counts)),
        "--field", f"repetitions={args.repetitions}",
        "--field", f"seed={args.seed}",
        "--field", f"world_seed={args.world_seed}",
        "--field", "enable_jfr=false",
    ]


def find_new_run(before_ids, runs, dispatched_at):
    cutoff = dispatched_at - timedelta(seconds=10)
    candidates = [
        row for row in runs
        if int(row["databaseId"]) not in before_ids
        and row.get("headBranch") is not None
        and row.get("createdAt") is not None
        and datetime.fromisoformat(row["createdAt"].replace("Z", "+00:00")) >= cutoff
    ]
    if len(candidates) > 1:
        candidates.sort(key=lambda row: row["createdAt"])
        # More than one candidate in the dispatch window is ambiguous; do not watch
        # or download someone else's run.
        raise RuntimeError("Multiple workflow_dispatch runs appeared in the dispatch window. Inspect Actions and select the intended run manually.")
    return candidates[0] if candidates else None


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.repetitions < 3:
        raise SystemExit("--repetitions must be at least 3 for bootstrap interval reporting.")
    if args.seed < 0:
        raise SystemExit("--seed must be non-negative.")
    if args.poll_seconds <= 0 or args.dispatch_timeout_seconds <= 0:
        raise SystemExit("Polling interval and dispatch timeout must be positive.")

    try:
        gh(["auth", "status", "--hostname", "github.com"])
        before = list_runs(args.repo, args.ref)
        before_ids = {int(row["databaseId"]) for row in before}
        dispatched_at = datetime.now(timezone.utc)
        result = gh(dispatch_command(args))
        print(result.stdout.strip() or f"Dispatched {WORKFLOW} on {args.ref}.")
        print("JFR is disabled. The workflow's guardian EULA approval check remains in force.")

        deadline = time.monotonic() + args.dispatch_timeout_seconds
        selected = None
        while time.monotonic() < deadline:
            selected = find_new_run(before_ids, list_runs(args.repo, args.ref), dispatched_at)
            if selected:
                break
            time.sleep(args.poll_seconds)
        if not selected:
            raise RuntimeError("Workflow dispatch was accepted, but its run ID was not found before the dispatch timeout.")

        run_id = int(selected["databaseId"])
        run_url = f"https://github.com/{args.repo}/actions/runs/{run_id}"
        print(f"Workflow run: {run_url}")
        if args.dispatch_only:
            return 0

        watched = gh(["run", "watch", str(run_id), "--repo", args.repo, "--exit-status"], check=False)
        if watched.stdout.strip():
            print(watched.stdout.strip())
        if watched.returncode != 0:
            print(watched.stderr.strip() or "Workflow failed or was blocked. Check the run's logs and approval gate.", file=sys.stderr)
            print(f"Run details: {run_url}", file=sys.stderr)
            return watched.returncode

        destination = args.output_dir / str(run_id)
        destination.mkdir(parents=True, exist_ok=True)
        downloaded = gh(["run", "download", str(run_id), "--repo", args.repo, "--dir", str(destination)], check=False)
        if downloaded.returncode != 0:
            raise RuntimeError(downloaded.stderr.strip() or "Workflow succeeded but artifact download failed.")
        if downloaded.stdout.strip():
            print(downloaded.stdout.strip())
        reports = list(destination.rglob("reliability-analysis.md")) + list(destination.rglob("work-equivalence.md"))
        print(f"Artifacts saved under: {destination.resolve()}")
        for report in sorted(set(reports)):
            print(f"Report: {report.resolve()}")
        return 0
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
