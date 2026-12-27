# AI-accessible GitHub Actions workflows

## Purpose

An AI-connected GitHub integration may be able to create branches and commits but lack the Actions API permission needed to invoke `workflow_dispatch`. The push-request route lets that AI start the **existing** benchmark workflow without adding a second execution implementation.

Use native `workflow_dispatch` when the connected integration has Actions write access. Otherwise use the push-request route below. Repository YAML cannot grant the external integration permissions it does not have.

## One request, one workflow run

The request path is always `benchmarks/ai-dispatch-request.json`. Create a **fresh branch from current `main` for each run**, using one of these prefixes:

| Request type | Branch prefix | Workflow |
|---|---|---|
| One or more selected server workloads | `ai-dispatch/multi-workload/<unique-id>` | `.github/workflows/build-and-benchmark-server.yml` |
| One workload across tick-count levels | `ai-dispatch/reliability-study/<unique-id>` | `.github/workflows/reliability-study.yml` |

Only a commit changing that exact request path on the matching prefix triggers a workflow. Branch creation alone does not. Do not reuse a request branch; the request commit is the immutable campaign-parameter record and the branch isolates concurrency.

The integration needs `Contents: write` to create the branch/commit, and its commit identity must be allowed to trigger push workflows. A GitHub Actions commit made with `GITHUB_TOKEN` does not recursively trigger another workflow.

## Select workloads rather than running everything

For the multi-workload workflow, set `workloads` to `all` or a comma-separated subset of the IDs:

- `tick-sprint`
- `entity-ai`
- `redstone-clock`
- `chunk-generation`

For example, `"workloads": "tick-sprint,redstone-clock"` runs only those two workload classes. The request can select `lithium-vs-gluon`, `suite-vs-gluon`, or `mod-variability-sweep`; the last option runs the currently eligible individual profiles, combined suite, and Gluon. It is now available through both the multi-workload and reliability-study request routes, and the manual multi-workload workflow selector. The request validator strictly checks field names/types, supported IDs, repetitions, seeds, duplicates, and bounds before pack building.

Example multi-workload request:

```json
{
  "workflow": "multi-workload",
  "campaign": "lithium-vs-gluon",
  "workloads": "tick-sprint,redstone-clock",
  "repetitions": 3,
  "seed": 20261228,
  "world_seed": "20261228"
}
```

The reliability workflow takes one `scenario` per request (`tick-sprint`, `entity-ai`, `redstone-clock`, or `chunk-generation`) and varies the listed `tick_counts`; `enable_jfr` should remain `false` for primary timing.

```json
{
  "workflow": "reliability-study",
  "campaign": "lithium-vs-gluon",
  "scenario": "entity-ai",
  "tick_counts": "10000,25000,50000",
  "repetitions": 12,
  "seed": 20261228,
  "world_seed": "20261228",
  "enable_jfr": false
}
```

The multi-workload route can select `mod-variability-sweep` together with any workload subset. Use it for ordinary per-workload comparisons across the individual-mod profiles. Use the reliability-study route when you need to compare multiple tick-count levels for one scenario. User-blocked candidates are excluded and are preserved only as `excluded_candidates` metadata; see [mod inventory](mod-inventory.md).

## AI-agent dispatch procedure

When the user explicitly requests a benchmark:

1. Read this guide and the target workflow from current `main`.
2. Confirm the campaign, selected workload(s)/scenario, blocks, tick counts, seeds, and JFR choice. Do not silently change experimental parameters.
3. Create a fresh branch from the current `main` SHA with the matching prefix and a unique, lowercase run ID.
4. Add exactly one file: `benchmarks/ai-dispatch-request.json`. Do not change code, workflows, configs, or docs on the request branch.
5. Confirm GitHub created the Actions run on that exact branch; report its URL and status.
6. Inspect the workflow conclusion and uploaded artifacts before reporting results.

A dispatch is a real benchmark launch, not a dry run. Do not create these branches/requests for ordinary repository edits.

## Request-branch lifecycle

The workflow copies the exact request JSON into the uploaded campaign artifact as `results/dispatch-request.json`.

- **Successful run:** after the campaign job and artifact-upload step succeed, a narrowly permissioned cleanup job deletes the one-use request branch. The Actions run and artifact remain as the durable execution record.
- **Failed, cancelled, or guardian-blocked run:** the request branch is retained for diagnosis; it is not auto-deleted.
- **Manual `workflow_dispatch`:** does not create a request branch and therefore does not run branch cleanup.

Only the cleanup job receives `contents: write`; benchmark jobs remain read-only. Cleanup validates the branch namespace before deletion. If cleanup itself fails, the branch remains and can be removed later; this does not change the benchmark result.

## Approval and trust requirements

Both workflow routes retain the live parent/legal-guardian approval check. The repository Actions variable `MCRT_GUARDIAN_EULA_APPROVED` must equal the text `true` on each run. The JSON request cannot set or override it. Never bypass this gate.

The push request path requires the integration's commit to trigger repository push workflows. If no run appears, verify the branch prefix, exact changed path, and integration permissions rather than adding arbitrary commits. If the integration cannot trigger pushes, use `workflow_dispatch` through an authorized GitHub connection with Actions write access or the authenticated local GitHub CLI dispatchers.

## Related references

- [Multi-workload protocol](multi-workload-benchmarks.md)
- [Local GitHub CLI and manual workflows](github-only-readiness.md)
- [Parent/guardian approval](parent-guardian-approval.md)
