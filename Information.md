# AI project brief

Read first for shared context. Load task-specific references only when needed.

## Scope and current state

Build reproducible, workload-specific comparisons of Minecraft Fabric **dedicated-server** performance. The repository owns the experiment definitions, matched-pack builder, randomized scheduler, server adapter, validation, telemetry, and analysis/reporting.

**Implemented:** four server workload classes (tick-sprint, entity-AI, redstone-clock, chunk-generation); isolated fresh process/state per observation; randomized paired blocks; setup/work checks; process and cgroup telemetry; paired analysis; optional JFR; local CLI and AI push-request dispatch. Build inputs and exact pins are defined in `configs/`.

**Validated in use:** the hosted-runner pipeline has exercised all four workloads. The redstone setup acknowledgement race has been fixed and the corrected setup smoke test passed. Declared setup checks are not equivalent to direct measurement of physical redstone updates. Historical measurements and their validity notes live in [results](results/README.md).

**Current limitations:** direct counters/completion barriers for AI/pathfinding, redstone updates, and timed chunk completion are incomplete. Per-thread CPU attribution and enforced CPU-allocation preflight are not yet complete. Real-client networking, client rendering, integrated-server testing, and local hardware testing are separate future test classes.

**Pending changes:** an unmerged review proposal adds automated diagnostics, expanded parallel-mod test designs, and a durable Krypton exclusion. No multithreaded mod-scaling campaign has run. **Krypton is user-blocked; never schedule or reintroduce it.** The current main-branch suite definition still contains its historical entry, so do not dispatch that profile until the configuration is reconciled. See [project status](summary.md) and [design history](docs/design-decisions.md).

## Design principles

1. Pin inputs and hold world, setup, warm-up, and measured work constant; vary only the intended factor.
2. Randomize arms within paired blocks and run sequentially on one worker. Blocks—not ticks or within-run samples—are independent repetitions.
3. Validate setup and completed work before interpreting speed; unverified work is not equivalent work.
4. Preserve raw observations, logs, schedules, hashes, host metadata, and invalid reasons; keep workloads and campaign hosts separate.
5. Distinguish instrument accuracy from display precision and direct counters from exposure/persistence proxies; profiling can perturb results.
6. Preserve least-privilege execution and the live fail-closed `MCRT_GUARDIAN_EULA_APPROVED=true` gate. Parent/legal-guardian review and authorization are required. Never bypass the gate.

## Task references

- **Code, implementation method, tools, metrics, source paths, data/artifact locations:** [agent reference](docs/agent-implementation-reference.md)
- **Randomization and statistics:** [benchmark protocol](docs/benchmark-protocol.md)
- **Workload setup, telemetry, and profiling:** [multi-workload protocol](docs/multi-workload-benchmarks.md)
- **CPU/thread scaling and parallel-mod designs:** [multithreaded protocol](docs/multithreaded-benchmarks.md)
- **Execution limits and partial-run recovery:** [Actions runtime](docs/github-actions-runtime.md)
- **Campaign dispatch:** [AI integration](docs/ai-workflow-access.md) · [local CLI/manual](docs/github-only-readiness.md)
- **Approval and candidate scope:** [guardian guide](docs/parent-guardian-approval.md) · [mod inventory](docs/mod-inventory.md) · [comparison scope](docs/gluon-comparison-scope.md)
- **Measured evidence and detailed progress:** [results](results/README.md) · [project status](summary.md)
- **Rationale and future test classes:** [design decisions](docs/design-decisions.md) · [network harness](docs/network-benchmark-harness.md) · [future scope](docs/future-testing-scope.md)

## Agent rules

Verify code, tests, workflows, and configs; they define implementation truth. Label claims **implemented / measured / planned / unverified**. Green CI is not benchmark evidence. Dispatch launches a real campaign: create an `ai-dispatch/**` request only when explicitly asked. Load no other references by default.
