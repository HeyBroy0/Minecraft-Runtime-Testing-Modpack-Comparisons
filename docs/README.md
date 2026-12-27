# Documentation index

Documentation is task-scoped. Start with [Information.md](../Information.md); load only the references needed for the task. This folder contains instructions, protocols, implementation references, and decision records—not benchmark result reports.

## Task routing

| Task | Canonical reference |
|---|---|
| Implementation map, source paths, artifact/data locations, metric semantics, tooling | [Agent implementation reference](agent-implementation-reference.md) |
| Randomization, pairing, validity, statistics, worker controls | [Benchmark protocol](benchmark-protocol.md) |
| Workload IDs, setup, telemetry, JFR, reliability study | [Multi-workload protocol](multi-workload-benchmarks.md) |
| Automated drift, autocorrelation, host-resource diagnostics, and false-discovery controls | [Benchmark analysis](benchmark-analysis.md) |
| Runner drift, cgroup telemetry, CPU allocation, parallel-workload designs | [Multithreaded benchmarks](multithreaded-benchmarks.md) · [Dimension and region workload designs](parallel-workload-designs.md) |
| Warm-up kinetics, convergence, and post-warm-up reporting | [Warm-up measurement protocol](warmup-measurement-protocol.md) |
| Public Actions quotas, per-job limits, cutoff and artifact recovery | [GitHub Actions runtime](github-actions-runtime.md) |
| Dispatch from an AI GitHub integration | [AI workflow access](ai-workflow-access.md) |
| Local GitHub CLI use, manual workflows, archive-based setup | [GitHub-only readiness](github-only-readiness.md) |
| Guardian approval, terms review, and revocation | [Parent/guardian approval](parent-guardian-approval.md) |
| Candidate inventory, exclusions, and research questions | [Mod inventory](mod-inventory.md) |
| Exact comparison arms, pins, and compatibility scope | [Gluon comparison scope](gluon-comparison-scope.md) |
| Future workloads and local test environments | [Future testing scope](future-testing-scope.md) |
| Real-client networking contract (design only) | [Network benchmark harness](network-benchmark-harness.md) |
| Implementation rationale, accepted decisions, and repository-change provenance | [Design decisions](design-decisions.md) |

## Current state and evidence

- [Current project status](../summary.md) — implemented components, constraints, current proposals, and remaining work. Not a campaign history.
- [Benchmark results index](../results/README.md) — curated measurements, campaign history, validity notes, and source Actions artifacts.

## Source-of-truth rules

Implementation claims come from code, tests, workflows, and checked-in configs. Measurement claims come from raw Actions artifacts and the report for that campaign. Protocol docs explain methods and limitations; they do not prove a planned test ran. PR descriptions record proposed changes until merged. Do not load all references for a routine task.
