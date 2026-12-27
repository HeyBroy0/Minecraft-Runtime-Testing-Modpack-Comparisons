# AI project brief

Default context: scope, progress, principles, and routing. Read this first; load only the reference needed for the task.

## Scope and current state

Build reproducible, workload-specific comparisons of Minecraft Fabric **dedicated-server** performance. Current target: Minecraft 26.3, Fabric Loader 0.20.1, Java 25, ephemeral GitHub Actions runners. Implemented: pinned matched-pack builds; four workloads (tick-sprint, entity-ai, redstone-clock, chunk-generation); isolated fresh server process/state per observation; seeded randomized paired blocks; setup/work checks; process and cgroup telemetry; analysis/reporting; optional JFR; local CLI and AI push-request dispatch.

**Measured:** reliability study 108/108; 11-configuration tick-sprint, entity-AI, and chunk-generation screens 396/396 each; corrected redstone setup smoke test 99/99. The redstone smoke verifies declared setup/work acknowledgements, **not** pulse/update throughput. Historical redstone rows with unloaded observer positions are invalid. Reports and caveats are indexed in [results](results/README.md).

**Pending on main:** [PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9) has green validation but remains open. It proposes automated block-aware diagnostics, expanded multithread test designs, and a persistent Krypton exclusion. These changes are not yet on `main`; no multithreaded mod-scaling campaign has run. **Krypton is user-blocked: do not schedule or reintroduce it.** Main's suite config still contains its old pin pending the PR.

**Not implemented:** protocol-aware real-client networking, client rendering, integrated-server tests, and local Windows/Ryzen performance testing. The network harness is a design contract, not a working driver.

## Design principles

1. **Equivalent work:** pin versions, dependencies, configs, world, setup, warm-up, and measurement window; vary only the intended factor.
2. **Paired randomization:** each arm runs once per block, randomized and sequentially on the same worker. The block is the independent repetition unit.
3. **Correctness before speed:** validate setup and completed work; never treat omitted work or unverified physical work as a performance gain.
4. **Evidence over rankings:** retain raw observations, logs, schedules, hashes, host metadata, and invalid reasons. Keep workloads/campaign hosts separate; avoid universal rankings from small samples.
5. **Honest measurement:** derived display precision is not instrument accuracy; exposure/persistence proxies are not direct game-event counters; profiling can perturb results.
6. **Safe execution:** pin and verify inputs, use least privilege, and preserve the live fail-closed `MCRT_GUARDIAN_EULA_APPROVED=true` gate. A parent/legal guardian must review the applicable terms and authorize benchmark activity. Never bypass the gate.

## Load by task

| Task | Reference |
|---|---|
| Source map, implementation method, tools, metric semantics, artifact/data locations | [Agent implementation reference](docs/agent-implementation-reference.md) |
| Randomization, pairing, validity, statistics | [Benchmark protocol](docs/benchmark-protocol.md) |
| Workload IDs, execution, telemetry, JFR, reliability design | [Multi-workload protocol](docs/multi-workload-benchmarks.md) |
| CPU/thread scaling, C2ME and other parallel-workload designs | [Multithreaded benchmarks](docs/multithreaded-benchmarks.md) |
| Actions quotas, timeout budget, partial-run recovery | [GitHub Actions runtime](docs/github-actions-runtime.md) |
| Dispatch from an AI GitHub integration | [AI workflow access](docs/ai-workflow-access.md) |
| Local CLI/manual or legacy archive workflow | [GitHub-only readiness](docs/github-only-readiness.md) |
| Guardian approval, scope, revocation | [Approval guide](docs/parent-guardian-approval.md) |
| Candidate inventory and exact comparison arms | [Mod inventory](docs/mod-inventory.md), [Gluon scope](docs/gluon-comparison-scope.md) |
| Interpret measured campaigns | [Results index](results/README.md), then the relevant report |
| Design rationale and PR provenance | [Design decisions](docs/design-decisions.md) |
| Networking, local hardware, future test classes | [Network harness](docs/network-benchmark-harness.md), [future scope](docs/future-testing-scope.md) |
| Detailed status, evidence, and backlog | [summary.md](summary.md) |
| All documentation routes | [docs index](docs/README.md) |

## Agent operating rules

- Code, tests, workflows, and checked-in configs define implementation truth; verify them before changing behavior.
- Label claims **implemented**, **measured**, **planned**, or **unverified**. Green CI is not proof of a valid Minecraft benchmark.
- Inspect affected tests/workflows, run relevant validation, and state exactly what passed.
- Dispatch is execution, not a dry run. Do not create an `ai-dispatch/**` request branch/file unless the user explicitly asks to launch a campaign.
- Never bypass the approval gate. Load references lazily; do not read the whole documentation set by default.
