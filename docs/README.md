# Documentation index

Start with [Information.md](../Information.md). Read only the task reference required; this index is a router, not a document to preload.

## Task routing

| Need | Read |
|---|---|
| Source paths, tools, artifacts, metrics, implementation flow | [Agent implementation reference](agent-implementation-reference.md) |
| Experimental validity, paired blocks, randomization, statistics | [Benchmark protocol](benchmark-protocol.md) |
| Existing workload setup, telemetry, JFR, reliability runs | [Multi-workload protocol](multi-workload-benchmarks.md) |
| Drift, autocorrelation, runner diagnostics, false-discovery controls | [Benchmark analysis](benchmark-analysis.md) |
| Warm-up windows, convergence, post-warm-up interval | [Warm-up protocol](warmup-measurement-protocol.md) |
| Worker scaling and CPU allocation | [Multithreaded protocol](multithreaded-benchmarks.md) · [Parallel workload designs](parallel-workload-designs.md) · [CPU campaign plan](../configs/cpu-scaling-campaign-plan.json) |
| Parallel campaign readiness and full modpack lock | [Campaign rollout](parallel-campaign-rollout.md) · [parallel campaign plan](../configs/parallel-mod-campaign-plan.json) · [full-pack lock schema](../configs/full-modpack-lock.schema.json) |
| Network client, Carpet telemetry, server sidecar, smoke gates | [Network harness](network-benchmark-harness.md) · [network-driver setup/run guide](../network-driver/README.md) · [network plan](../configs/network-test-plan.json) |
| AI-connected dispatch and selected workloads | [AI workflow access](ai-workflow-access.md) |
| Local CLI, manual workflows, archive inputs | [GitHub-only readiness](github-only-readiness.md) |
| Actions timeout, cutoffs, artifact recovery | [Actions runtime](github-actions-runtime.md) |
| Parent/guardian authorization and revocation | [Approval guide](parent-guardian-approval.md) |
| Mod candidate research and exclusions | [Mod inventory](mod-inventory.md) |
| Gluon arms and compatibility scope | [Gluon comparison scope](gluon-comparison-scope.md) |
| Future workloads and local environments | [Future testing scope](future-testing-scope.md) |
| Accepted rationale and PR/commit history | [Design decisions](design-decisions.md) |
| How to edit, split, consolidate, and verify docs | [Documentation maintenance](documentation-maintenance.md) |

## State and evidence

- [Current status](../summary.md) is authoritative for implementation and blockers.
- [Results index](../results/README.md) is authoritative for committed measurements and report history.
- configs/ contains machine-readable plans/contracts; use them as the schema source where documented.

## Source-of-truth rules

Code, tests, workflows, and configs define implementation. Raw Actions artifacts and their report define measurements. Protocol docs define method, not proof of execution. A PR describes proposed changes until merged. Never infer a successful live test from green CI.
