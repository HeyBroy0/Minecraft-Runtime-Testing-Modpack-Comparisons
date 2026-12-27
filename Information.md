# AI project brief

Default AI context: project scope, status, principles, and task routing. Read this first; load other references only when relevant.

## Scope and status

Reproducible, workload-specific comparisons of Minecraft Fabric **dedicated-server** performance. Target: Minecraft 26.3, Fabric Loader 0.20.1, Java 25, ephemeral GitHub Actions runners.

**Implemented:** pinned matched-pack builder; tick-sprint, entity-AI, redstone-clock, and chunk-generation workloads; isolated fresh process/state per observation; randomized paired blocks; setup/work checks; process and cgroup telemetry; analysis/reporting; optional JFR; local CLI and AI push-request dispatch.

**Measured:** reliability study 108/108; tick-sprint, entity-AI, and chunk-generation screens 396/396 each; corrected redstone setup smoke 99/99. The smoke verifies declared acknowledgements, not redstone pulse throughput. Historical redstone rows with unloaded observers are invalid. See [results](results/README.md).

**Pending:** [PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9) has green CI but is not merged. It proposes automatic diagnostics, expanded worker/candidate test designs, and a persistent Krypton exclusion. No multithreaded mod-scaling campaign has run. **Krypton is user-blocked; never schedule or reintroduce it.** Main's suite config still contains its old pin pending the PR.

**Not implemented:** protocol-aware real-client networking, client rendering, integrated-server tests, and local Windows/Ryzen performance tests. The network harness is a design contract, not a driver.

## Design principles

1. **Equivalent work:** pin versions, dependencies, config, world, setup, warm-up, and measurement window; vary only the intended factor.
2. **Paired randomization:** each arm runs once per randomized block, sequentially on the same worker. The block is the independent unit.
3. **Correctness first:** verify setup and completed work; unverified work is not evidence of a speedup.
4. **Preserve evidence:** retain raw observations, logs, schedules, hashes, host metadata, and invalid reasons; keep workloads and campaign hosts separate.
5. **Interpret honestly:** derived precision is not instrument accuracy; exposure/persistence proxies are not direct event counters; profiling can perturb results.
6. **Execute safely:** pin/verify inputs and preserve the live fail-closed `MCRT_GUARDIAN_EULA_APPROVED=true` gate. Parent/legal-guardian review and authorization are required. Never bypass the gate.

## Load by task

| Task | Reference |
|---|---|
| Implementation, tools, metrics, source paths, artifact/data locations | [Agent implementation reference](docs/agent-implementation-reference.md) |
| Randomization, pairing, validity, statistics | [Benchmark protocol](docs/benchmark-protocol.md) |
| Workloads, telemetry, JFR, reliability design | [Multi-workload protocol](docs/multi-workload-benchmarks.md) |
| CPU/thread scaling and parallel-mod test designs | [Multithreaded protocol](docs/multithreaded-benchmarks.md) |
| Actions limits, timeout, partial-run recovery | [Actions runtime](docs/github-actions-runtime.md) |
| AI integration dispatch / local CLI and manual workflow | [AI workflow access](docs/ai-workflow-access.md), [GitHub-only readiness](docs/github-only-readiness.md) |
| Approval/revocation; candidate inventory and comparison arms | [Approval](docs/parent-guardian-approval.md), [mod inventory](docs/mod-inventory.md), [Gluon scope](docs/gluon-comparison-scope.md) |
| Measured results / detailed progress | [Results index](results/README.md), [project summary](summary.md) |
| Design rationale; networking and future test classes | [Design decisions](docs/design-decisions.md), [network harness](docs/network-benchmark-harness.md), [future scope](docs/future-testing-scope.md) |

## Agent rules

- Code, tests, workflows, and checked-in configs define implementation truth; verify them before changing behavior.
- Label claims **implemented**, **measured**, **planned**, or **unverified**. Green CI does not prove a valid benchmark.
- Dispatch launches a real campaign. Do not create an `ai-dispatch/**` request unless explicitly asked.
- Never bypass the approval gate. Do not load every reference by default.
