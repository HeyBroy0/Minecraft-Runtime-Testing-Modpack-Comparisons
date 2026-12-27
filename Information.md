# AI project brief

Read first for shared context; load task references only when needed.

## Scope and status

Compare Minecraft Fabric **dedicated-server** performance under reproducible, workload-specific conditions. Current target: Minecraft 26.3 / Fabric Loader 0.20.1 / Java 25 on ephemeral GitHub Actions runners.

**Implemented:** pinned matched-pack builds; tick-sprint, entity-AI, redstone-clock, and chunk-generation workloads; isolated observations; randomized paired blocks; setup/work checks; process/cgroup telemetry; analysis; optional JFR; CLI and AI push-request dispatch.

**Measured:** reliability 108/108; tick-sprint, entity-AI, and chunk-generation screens 396/396 each; corrected redstone setup smoke 99/99. Smoke checks acknowledgements, not redstone pulse throughput. Historical redstone rows with unloaded observers are invalid. [Results](results/README.md).

**Pending:** [PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9) (CI green, not merged) proposes automated diagnostics, parallel-mod test designs, and a persistent Krypton exclusion. No multithreaded mod-scaling campaign has run. **Krypton is user-blocked; never schedule or reintroduce it.** Main's suite config still has its old pin.

**Not implemented:** real-client networking, client rendering, integrated-server, and local Windows/Ryzen tests. The network harness is a design contract, not a driver.

## Design principles

1. Pin inputs and hold world, setup, warm-up, and measured work constant; vary only the intended factor.
2. Randomize arms within paired blocks and run sequentially on one worker. Blocks—not ticks or samples—are independent repetitions.
3. Validate setup and completed work before interpreting speed; unverified work is not equivalent work.
4. Preserve raw observations, logs, schedules, hashes, host metadata, and invalid reasons; separate workloads and campaign hosts.
5. Distinguish instrument accuracy from display precision and direct counters from exposure/persistence proxies; profiling can perturb results.
6. Pin/verify inputs and preserve the live fail-closed `MCRT_GUARDIAN_EULA_APPROVED=true` gate. Parent/legal-guardian review and authorization are required. Never bypass it.

## Task references

- **Code, implementation, tools, metrics, data/artifact paths:** [agent reference](docs/agent-implementation-reference.md)
- **Randomization/statistics:** [benchmark protocol](docs/benchmark-protocol.md)
- **Workloads/telemetry/JFR:** [multi-workload protocol](docs/multi-workload-benchmarks.md)
- **CPU/thread scaling and parallel-mod designs:** [multithreaded protocol](docs/multithreaded-benchmarks.md)
- **Actions limits/partial-run recovery:** [runtime guide](docs/github-actions-runtime.md)
- **Dispatch:** [AI integration](docs/ai-workflow-access.md) · [local CLI/manual](docs/github-only-readiness.md)
- **Approval and candidates:** [guardian guide](docs/parent-guardian-approval.md) · [mod inventory](docs/mod-inventory.md) · [comparison scope](docs/gluon-comparison-scope.md)
- **Evidence/progress:** [results](results/README.md) · [summary](summary.md)
- **Rationale/future classes:** [design decisions](docs/design-decisions.md) · [network harness](docs/network-benchmark-harness.md) · [future scope](docs/future-testing-scope.md)

## Agent rules

Verify code, tests, workflows, and configs; they define implementation truth. Label claims **implemented / measured / planned / unverified**. Green CI is not benchmark evidence. Dispatch launches a real campaign: create an `ai-dispatch/**` request only when explicitly asked. Load no other references by default.
