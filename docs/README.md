# Documentation index

Documentation is task-scoped. Start with [Information.md](../Information.md); open only the references needed for the current task. This folder contains instructions, protocols, design references, and decision records—not benchmark result reports.

## Task routing

| Task | Canonical reference |
|---|---|
| Implementation map, source paths, artifacts/data locations, metric semantics, tools | [Agent implementation reference](agent-implementation-reference.md) |
| Randomization, pairing, validity, statistics, worker controls | [Benchmark protocol](benchmark-protocol.md) |\n| Automated block drift, time trends, autocorrelation, resources, false-discovery policy | [Benchmark analysis](benchmark-analysis.md) |
| Runner drift, cgroup telemetry, main-thread pressure, C2ME scaling | [Multithreaded benchmarks](multithreaded-benchmarks.md) |
| Public Actions quotas, per-job limits, cutoff and artifact recovery | [GitHub Actions runtime](github-actions-runtime.md) |
| Workload IDs, telemetry, JFR, reliability experiment | [Multi-workload protocol](multi-workload-benchmarks.md) |
| Dispatch from an AI GitHub integration | [AI workflow access](ai-workflow-access.md) |
| Local GitHub CLI use, manual workflows, archive-based setup | [GitHub-only readiness](github-only-readiness.md) |
| Guardian approval, terms review, and revocation | [Parent/guardian approval](parent-guardian-approval.md) |
| Candidate inventory and research questions | [Mod inventory](mod-inventory.md) |
| Exact Gluon/Lithium/server-suite arms and pins | [Gluon comparison scope](gluon-comparison-scope.md) |
| Future workloads and local test environments | [Future testing scope](future-testing-scope.md) |
| Real-client networking contract (design only) | [Network benchmark harness](network-benchmark-harness.md) |
| Why the system is designed this way; decisions captured from merged PRs | [Design decisions](design-decisions.md) |

## Progress and results

- [Detailed project status](../summary.md) — implementation state, campaign history, findings, active run, and backlog.
- [Benchmark results index](../results/README.md) — curated reports and source Actions artifacts. Results are deliberately kept outside docs/.

## Source-of-truth rules

Implementation claims come from code, tests, workflows, and checked-in configs. Measurement claims come from raw Actions artifacts and the report for that campaign. Protocol docs explain methods and limitations; they do not prove a planned test ran. Do not load all references for a routine task.
