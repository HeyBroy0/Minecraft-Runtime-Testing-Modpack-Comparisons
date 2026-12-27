# AI-accessible GitHub Actions workflows

## Why this dispatch path exists

The benchmark workflows support GitHub's `workflow_dispatch` event, but an AI-connected GitHub integration may have repository-content write access without exposing the Actions API operation needed to call `workflow_dispatch`. Repository YAML cannot grant that missing permission to an external integration.

To keep the workflows callable by an AI agent using the repository's branch and file tools, the two benchmark workflows also accept a narrowly scoped **push request**. The agent creates a fresh branch from `main` and commits one validated JSON request file. That commit triggers the existing benchmark workflow; it does not create a second implementation of the benchmark.

This path requires the connected GitHub integration to have permission to create branches and commits (`Contents: write`). The integration's commit identity must be allowed to trigger repository push workflows. A commit made by GitHub Actions using the special `GITHUB_TOKEN` does not recursively trigger workflows; if an integration suppresses push events, use a connection/token that can trigger Actions or grant the integration the official Actions `write` permission and use native `workflow_dispatch`.

## Supported request routes

The request file path is always:

`benchmarks/ai-dispatch-request.json`

Use a new branch for every run. Do not reuse a branch: the branch name is the run's isolation/concurrency key, and the request commit is the immutable record of the selected parameters.

| Workflow | Branch prefix | Actions workflow |
|---|---|---|
| Multi-workload comparison | `ai-dispatch/multi-workload/<unique-id>` | `.github/workflows/build-and-benchmark-server.yml` |
| Reliability study | `ai-dispatch/reliability-study/<unique-id>` | `.github/workflows/reliability-study.yml` |

The trigger requires both the matching branch prefix and a commit that changes the exact request-file path. A branch creation alone does not run anything; the request-file commit is the trigger.

## Multi-workload request

Example contents for `benchmarks/ai-dispatch-request.json`:

```json
{
  "workflow": "multi-workload",
  "campaign": "lithium-vs-gluon",
  "workloads": "all",
  "repetitions": 3,
  "seed": 20261228,
  "world_seed": "20261228"
}
```

Allowed campaigns are `lithium-vs-gluon`, `suite-vs-gluon`, and `mod-variability-sweep`. The mod-variability sweep uses a common Fabric API baseline plus separate candidate packs for Lithium, ServerCore, Alternate Current, Fast Noise (+ ZConfig), FerriteCore, ModernFix-mVUS, Krypton, Clumps, the combined server suite, and Gluon. For reliability studies, the scenario must be one of `tick-sprint`, `entity-ai`, `redstone-clock`, or `chunk-generation`. Repetitions are bounded to 3–12; seeds must be non-negative 32-bit integers and world seeds must be signed 64-bit integers.

## Reliability-study request

Example contents:

```json
{
  "workflow": "reliability-study",
  "campaign": "lithium-vs-gluon",
  "scenario": "tick-sprint",
  "tick_counts": "10000,25000,50000",
  "repetitions": 12,
  "seed": 20261228,
  "world_seed": "20261228",
  "enable_jfr": false
}
```

Scenarios are limited to the four benchmark workloads. At least two distinct tick counts are required; each must be between 1 and 1,000,000. Repetitions are bounded to 3–12. JFR must be a JSON boolean and should remain `false` for primary performance measurements because profiling adds overhead.

The parser in `scripts/ai-dispatch-request.py` rejects missing or extra fields, unknown campaign/workload/scenario IDs, duplicate values, invalid types, out-of-range numbers, and multi-line values before any pack build or Minecraft launch. It writes only validated `MCRT_*` environment variables for the selected existing workflow.

## AI-agent procedure

When the user explicitly asks to launch a benchmark:

1. Read this document and the target workflow from the current `main` branch.
2. Confirm the requested campaign, workload/scenario, repetition count, seeds, and JFR setting. Do not silently change experimental parameters.
3. Create a fresh branch from the current `main` commit using the appropriate prefix above and a unique, lowercase ID.
4. Add exactly one file, `benchmarks/ai-dispatch-request.json`, containing the appropriate schema above. Do not change workflow code, scripts, matrices, or other files on the dispatch branch.
5. Find the Actions run by its workflow name and exact branch. Report its run URL and status; do not claim it started until GitHub reports the run.
6. When it completes, inspect the conclusion and artifacts before reporting benchmark results.

For repository edits that are not an explicit request to run a benchmark, do not create an `ai-dispatch/**` branch or the request file. The push is an execution request, not a harmless configuration commit.

## Safety and authorization

Both push routes enter the same existing workflows and retain the mandatory, per-run parent/legal-guardian approval check for the Minecraft EULA and Microsoft Services Agreement. The request schema cannot set or override `MCRT_GUARDIAN_EULA_APPROVED`; the workflow reads the live repository variable and fails closed unless it is exactly `true`.

The workflows continue to use read-only repository permissions during execution, pinned build inputs, randomized sequential runs, and the existing six-hour job timeout. The dispatch commit does not distribute Minecraft server files; the workflow's artifact policy remains unchanged.

If the push-triggered run does not appear, do not retry with arbitrary commits. Check that the branch and path match the table, that the integration has Contents write access, and that its commit identity is permitted to trigger Actions. If the connected integration only has read access or its commits suppress Actions events, repository configuration alone cannot fix that limitation; use native `workflow_dispatch` through a GitHub connection with Actions write access or an authenticated local GitHub CLI session.

## Related documentation

- [Multi-workload benchmark protocol](multi-workload-benchmarks.md)
- [Parent/guardian approval](parent-guardian-approval.md)
- [Reliability-study workflow](../.github/workflows/reliability-study.yml)
- [Multi-workload workflow](../.github/workflows/build-and-benchmark-server.yml)
