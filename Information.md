# AI project brief

Read first for shared context. Load task-specific references only when needed.

## Scope and current state

Build reproducible, workload-specific comparisons of Minecraft Fabric **dedicated-server** performance. The repository owns the experiment definitions, matched-pack builder, randomized scheduler, server adapter, validation, telemetry, and analysis/reporting.

**Implemented:** four server workload classes (tick-sprint, entity-AI, redstone-clock, chunk-generation); isolated fresh process/state per observation; randomized paired blocks; setup/work checks; process and cgroup telemetry; paired analysis; optional JFR; local CLI and AI push-request dispatch. Build inputs and exact pins are defined in `configs/`.

**Validated in use:** the hosted-runner pipeline has exercised all four existing workloads. The redstone setup acknowledgement race has been fixed and the corrected setup smoke test passed. Declared setup checks are not equivalent to direct measurement of physical redstone updates. Historical measurements and their validity notes live in [results](results/README.md).

**Current limitations:** direct counters/completion barriers for AI/pathfinding, redstone updates, and timed chunk completion are incomplete. Per-thread CPU attribution and enforced CPU-allocation preflight are not yet complete. The existing adapter does not capture the new warm-up window schema, and there is no protocol-aware real Minecraft client driver. No multithreaded mod-scaling campaign has run.

**Current branch additions (not yet merged):** warm-up result analysis and Markdown rendering; design/test schemas for C2ME and Async 1/2/3/4-worker campaigns; dimension/island/lighting workload specifications; and a network client-driver result contract plus loopback-load plan. These additions are not proof of mod runtime correctness or actual network benchmark execution. See [warm-up protocol](docs/warmup-measurement-protocol.md), [parallel workload designs](docs/parallel-workload-designs.md), and [network harness](docs/network-benchmark-harness.md). **Krypton remains user-blocked and excluded from active build profiles.** Historical campaigns are unchanged.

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
- **CPU/thread scaling and parallel-mod designs:** [multithreaded protocol](docs/multithreaded-benchmarks.md) · [dimension/region workload designs](docs/parallel-workload-designs.md) · [CPU scaling campaign plan](../configs/cpu-scaling-campaign-plan.json)
- **Warm-up kinetics and post-warm-up analysis:** [warm-up protocol](docs/warmup-measurement-protocol.md)
- **Execution limits and partial-run recovery:** [Actions runtime](docs/github-actions-runtime.md)
- **Campaign dispatch:** [AI integration](docs/ai-workflow-access.md) · [local CLI/manual](docs/github-only-readiness.md)
- **Approval and candidate scope:** [guardian guide](docs/parent-guardian-approval.md) · [mod inventory](docs/mod-inventory.md) · [comparison scope](docs/gluon-comparison-scope.md)
- **Measured evidence and detailed progress:** [results](results/README.md) · [project status](summary.md)
- **Rationale and future test classes:** [design decisions](docs/design-decisions.md) · [network harness](docs/network-benchmark-harness.md) · [network load plan](../configs/network-test-plan.json) · [future scope](docs/future-testing-scope.md)

## Agent rules

Verify code, tests, workflows, and configs; they define implementation truth. Label claims **implemented / measured / planned / unverified**. Green CI is not benchmark evidence. Dispatch launches a real campaign: create an `ai-dispatch/**` request only when explicitly asked. Load no other references by default.
