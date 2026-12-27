# AI Onboarding Brief

> Read this first. It is the smallest reliable project context for a new AI agent or contributor.
> Reviewed: 2026-12-26 · Canonical branch: main

## Project

Build a reproducible system for comparing Minecraft Fabric runtime performance across optimization mods and configurations. The current implementation focuses on dedicated-server campaigns on ephemeral GitHub Actions runners. The goal is to compare the cost of equivalent work, preserve evidence, and produce workload-specific conclusions—not to rank mods from FPS/TPS headlines.

## Current scope and verified state

**Active scope:** Minecraft 26.3, Fabric Loader 0.20.1, Java 25, dedicated-server packs, sequential execution, seeded randomized blocks, raw observations, paired analysis, and GitHub Actions artifacts.

**Implemented:** pinned Fabric pack builder; generated runtime matrices; four selectable server workloads; fresh server process/state per observation; randomized configuration and workload order; server startup/setup/measurement timing; Linux process-tree CPU, memory, thread and I/O counters; persisted terrain-chunk accounting; setup acknowledgement and work-count assertions; automatic work-equivalence reports; validation and paired analysis; Markdown reports; optional JFR diagnostics; and local GitHub CLI dispatchers for standard campaigns and the guarded reliability study.

**Measured:** four three-arm campaigns completed (90 observations carried the old adapter-valid flag). A post-hoc audit found all historical redstone placements failed because their chunks were not loaded, so those rows are not valid redstone evidence. The historical villager runs did summon 36 entities each, but their spread selector was a no-op; the entities were already at fixed grid positions. The corrected adapter now validates setup work counters. Compare candidates only against their own campaign baseline; different campaigns used different runner CPU models.

**Not yet completed:** a corrected redstone campaign; the designed 108-run sprint-length/block-count reliability study; direct per-tick latency histograms; continuous hardware temperature/effective-clock/power telemetry; actual pathfinding-decision and redstone-update counters; real-client networking/multiplayer; client rendering; integrated-server testing; and a local Windows/Ryzen runner. A passing CI workflow is not a Minecraft benchmark.

## Non-negotiable design principles

1. **Equivalent work:** pin game/loader/Java, mods and dependencies, config, world, workload, warm-up, and measurement window. Change only the intended candidate and required dependencies.
2. **Paired randomized blocks:** every configuration appears once per block in seeded randomized order. Execute arms sequentially on one worker. Treat the block—not ticks or samples within one process—as the independent repetition unit.
3. **Workload-specific conclusions:** keep unlike workloads separate. Begin with baseline versus one candidate; test combinations only when evidence or a plausible interaction warrants it.
4. **Evidence first:** preserve raw JSON, logs, schedule, hashes, host metadata, and invalid-run reasons. Never silently discard failures or invent values.
5. **Correctness before speed claims:** distinguish cheaper equivalent work from lower update frequency, reduced fidelity, omitted work, or changed simulation behavior.
6. **Measurement honesty:** derived MSPT precision is not timer accuracy; workload-exposure proxies are not direct work counters; profiler runs can have overhead.
7. **Safe execution:** use trusted inputs and least privilege. A parent/legal guardian must review the current Minecraft EULA and Microsoft Services Agreement and authorize the benchmark activity. Each benchmark workflow must read the live repository Actions variable `MCRT_GUARDIAN_EULA_APPROVED` at the start of every run and proceed only when it is exactly `true`. Never bypass, remove, or cache this check.

## How an agent should work

- Treat checked-in code, schemas, configs, tests, and workflows as authoritative for what is implemented. Documentation is an index and explanation; verify relevant source before changing behavior.
- Label statements as implemented, measured, planned, candidate, or unverified. Do not imply a plan has run.
- Before changing code, inspect the affected adapter/script, input schema/config, workflow, and tests. Run the validation suite after code changes and state exactly what passed.
- For analysis, inspect raw observations and invalid reasons, then paired block results. Separate observations, interpretations, hypotheses, and recommendations.
- For new mods/tools, verify exact Minecraft 26.3, Fabric, Java, dependency, runtime-side, license, and runner compatibility. Compatibility with another game version is not proof.
- Do not launch costly campaigns or modify personal-machine state as part of ordinary code validation. Use the documented approval process and task-specific workflow.

## Load only the context needed for the task

| Task | Read next |
|---|---|
| Understand implementation, source paths, workflow behavior, metric semantics, artifacts/data locations, or tool choices | [Agent implementation reference](docs/agent-implementation-reference.md) |
| Change scheduling, measurements, workloads, analysis, or campaign design | [Benchmark protocol](docs/benchmark-protocol.md) and [multi-workload protocol](docs/multi-workload-benchmarks.md) |
| Dispatch a normal server campaign | [Benchmark dispatcher](scripts/dispatch-benchmark.py) and [GitHub-only readiness](docs/github-only-readiness.md) |
| Dispatch and collect the tick-length/block-count experiment | [Reliability-study dispatcher](scripts/dispatch-reliability-study.py) and [GitHub-only readiness](docs/github-only-readiness.md) |
| Understand the exact Gluon/Lithium/server-suite pins and comparison arms | [Gluon comparison scope](docs/gluon-comparison-scope.md) |
| Interpret completed benchmark outcomes | [Four-workload results](docs/benchmark-results-2026-12-26-multi-workload.md) and [tick-sprint results](docs/benchmark-results-2026-12-26.md) |
| Evaluate a mod or assemble a pack | [Mod inventory and research](docs/mod-inventory.md) |
| Plan local Ryzen, client, integrated-server, or future workloads | [Future testing scope](docs/future-testing-scope.md) |
| Design real-client networking | [Network benchmark harness](docs/network-benchmark-harness.md) |
| Prepare or troubleshoot GitHub-only execution | [GitHub-only readiness](docs/github-only-readiness.md) and [parent/guardian approval](docs/parent-guardian-approval.md) |

The current progress snapshot and document index are in [summary.md](summary.md). Do not load every reference document by default.

## Source-of-truth order

1. **Implementation:** current code, tests, workflows, and checked-in configs establish what the repository actually does.
2. **Measured evidence:** raw Actions artifacts and the corresponding campaign report establish what ran and what was observed.
3. **Task-specific protocol docs:** explain measurement definitions, constraints, and intended methods.
4. **This brief and summary.md:** provide orientation and routing. Update them when project scope or verified status changes; keep detailed research in the linked references.
