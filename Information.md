# AI project brief

> Default AI context. Read this file first; load one task-specific reference only when needed.

## Scope and state

Build reproducible, workload-specific comparisons of Minecraft Fabric dedicated-server performance. The active platform is Minecraft 26.3, Fabric Loader 0.20.1, Java 25, and ephemeral GitHub Actions runners.

**Implemented:** pinned matched-pack builder; four server workloads; fresh process/state per observation; seeded randomized paired blocks; setup/work-count validation; process-tree telemetry; persisted-chunk accounting; paired analysis and reports; optional JFR; local GitHub CLI dispatchers; AI-accessible workflow requests.

**Evidence:** four historical campaigns completed (90 observations). The earlier multi-workload redstone setup failed to place its observers, so those rows are invalid redstone evidence. Corrected setup checks are implemented. Reliability study [#52058007471](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471) completed 108/108 runs; see the [report](results/reliability-study-2026-12-27.md). The expanded 11-configuration sweep completed tick-sprint, entity-AI, and chunk-generation (396/396 valid runs in each); see the [variability screen](results/mod-variability-screen-2026-12-27.md). Corrected redstone smoke retest [#52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624) completed 99/99 observations with all declared setup/work checks passing. See [results](results/README.md). Post-dispatch validation [#52059615805](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52059615805) passed.

**Not implemented:** real-client networking, rendering, integrated-server tests, or a local Windows/Ryzen runner. The network harness is a design reference, not a working driver.

## Design principles

1. **Equivalent work:** pin versions, dependencies, config, world, setup, warm-up, and measurement window; change only the intended comparison factor.
2. **Paired randomized blocks:** run each arm once per block, in randomized order, sequentially on the same worker. The block is the independent repetition unit.
3. **Correctness before speed:** verify setup and completed work; distinguish lower cost from omitted work, reduced fidelity, or changed behavior.
4. **Evidence over headlines:** retain raw observations, logs, schedules, hashes, host metadata, and invalid-run reasons. Keep workloads separate; never infer a universal mod ranking from a small sample.
5. **Honest measurement:** derived precision is not instrument accuracy; exposure proxies are not direct work counters; profiling can add overhead.
6. **Safe execution:** trust and pin inputs; use least privilege. Every Minecraft workflow must check the live MCRT_GUARDIAN_EULA_APPROVED Actions variable and fail closed unless it is exactly true. A parent/legal guardian must review the applicable terms and authorize the activity. Never bypass this gate.

## Load by task

| Task | Read only as needed |
|---|---|
| Source paths, implementation, metrics, artifacts/data locations, tool choices | [Agent implementation reference](docs/agent-implementation-reference.md) |
| Scheduling, pairing, statistics, validity | [Benchmark protocol](docs/benchmark-protocol.md) |
| GitHub Actions limits, timeout budgeting, partial-run preservation | [GitHub Actions runtime](docs/github-actions-runtime.md) |
| Workloads, telemetry, JFR, reliability design | [Multi-workload protocol](docs/multi-workload-benchmarks.md) |\n| Automated drift, autocorrelation, host resources, and FDR controls | [Benchmark analysis](docs/benchmark-analysis.md) |
| Start a real benchmark through an AI GitHub integration | [AI workflow access](docs/ai-workflow-access.md) |
| Human/local GitHub CLI setup or archive workflow | [GitHub-only readiness](docs/github-only-readiness.md) |
| Approval, scope, or revocation | [Parent/guardian guide](docs/parent-guardian-approval.md) |
| Interpret measurements | [Results index](results/README.md), then the relevant report |
| Candidate mods / exact comparison arms | [Mod inventory](docs/mod-inventory.md) and [Gluon scope](docs/gluon-comparison-scope.md) |
| Networking, local hardware, future test classes | [Network harness](docs/network-benchmark-harness.md) and [future scope](docs/future-testing-scope.md) |
| Current detailed progress and backlog | [summary.md](summary.md) |
| All documentation routes | [docs index](docs/README.md) |

## Agent operating rules

- Krypton is user-blocked due to reported target-modpack compatibility problems. Its pinned identity remains in configs/server-build-suite.json under excluded_candidates; do not schedule or rediscover it unless explicitly re-enabled.\n- The 1/2/4/8/16 thread matrix is a design only. Require cpuset and cgroup CPU quota verification; four-vCPU hosted runners support genuine scaling only through 1/2/4.\n- Code, tests, workflows, and checked-in configs determine implementation truth. Verify the affected sources before changing behavior.
- Label facts as implemented, measured, planned, or unverified. A passing CI run is not a Minecraft benchmark.
- For code changes, inspect affected tests and workflows, run the relevant validation, and report exactly what passed.
- A dispatch request is a real benchmark, not a dry run. Do not create an ai-dispatch/** branch or request file unless the user explicitly asks to launch a campaign. Never alter or bypass the approval gate.
- Do not load every reference by default. Start here, route by task, and consult raw Actions artifacts when validating results.
