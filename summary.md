# Current project status

This file describes the current repository state and unresolved work. It is not a campaign log; historical measurements, per-run data, and comparison findings belong in [results](results/README.md). Start with [Information.md](Information.md) for default AI context.

## Implemented

| Component | Current repository state |
|---|---|
| Pack construction | Builds matched baseline/candidate Fabric server packs from pinned, checked-in definitions; exact versions and artifact identities live in `configs/`. |
| Workload definitions | Four selectable dedicated-server workloads: synthetic tick sprint, entity AI, redstone clock, and chunk generation. |
| Scheduling and isolation | Seeded randomized paired blocks; configurations run sequentially on one worker; each observation gets a fresh server process and isolated state. |
| Server adapter | Startup/readiness, setup acknowledgements, work-count assertions, measured commands, structured output/logs, safe archive handling, and process shutdown. |
| Measurement | Startup/setup/measurement timing; process-tree CPU, RSS, threads, page faults, context switches and I/O; host fingerprint; cgroup-v2 CPU/memory pressure data where available. |
| Analysis | Valid/invalid run handling, per-configuration summaries, paired block differences, reports, reliability analysis, and work-equivalence outputs. |
| Tooling | Local GitHub CLI dispatchers and a validated AI request-commit route for starting the existing workflows. |
| Approval | Minecraft-capable workflows retain the live, fail-closed parent/legal-guardian approval check. |

The implementation details, source paths, artifact schema, metric semantics, and tooling decisions are in [Agent implementation reference](docs/agent-implementation-reference.md).

## Current validation and limitations

The pipeline has been exercised on hosted runners across all four implemented workload classes. The redstone setup-acknowledgement race has been fixed; the corrected setup smoke test passed. This verifies the declared placement, force-load, and synthetic-tick checks—not physical redstone pulse/update throughput. Historical results and all sample counts are in [results](results/README.md).

Important measurement limitations remain:

- Entity-count/exposure checks do not directly count AI decisions or pathfinding work.
- Redstone setup acknowledgements do not directly count pulses or updates.
- Force-load acknowledgements and persisted Anvil region-table deltas are not direct timed chunk-completion counters.
- Process-tree totals do not identify per-thread CPU use or isolate the Minecraft Server thread.
- Derived MSPT display precision is not instrument accuracy; JFR is diagnostic and can perturb measurements.
- Hosted-runner measurements are not measurements of a local target machine. Compare arms within a campaign/host.

## Warm-up, multithreaded workloads, and network test readiness

The feature branch `analysis/warmup-parallel-network-prep` adds a warm-up analysis schema and reporting path. If a run artifact includes versioned 30-second warm-up windows, the analyzer derives first-60-second and first-300-second work, time-to-steady-state, stabilized throughput, and separate post-warm-up metrics. The Markdown report lists warm-up convergence per configuration. This is **analysis support only**: `adapters/server.py` does not yet produce those warm-up windows or direct candidate-specific work counters.

The branch also adds a design-only C2ME/Async campaign plan: three separate workloads, 1/2/3/4 pool settings, eight paired blocks, 32 observations each, 96 total. Candidate pins are C2ME `JlCCrfKD` and Async `5tXWKEUf`; both are alpha. Profile-specific configuration overlays and runtime pool verification still need implementation before execution. See [CPU scaling plan](configs/cpu-scaling-campaign-plan.json).

Dimension/region work specifications cover Worldthreader fixed-total and fixed-per-dimension work models, Fabrolia islands, and ScalableLux light-update regions. Their tests validate design arithmetic and schema only. Fabrolia's currently published Fabric files target Minecraft 26.4/26.4.1, while this repository's pack matrix is 26.3; do not mix versions. See [parallel workload designs](docs/parallel-workload-designs.md).

The network plan proposes 1/5/10 clients, eight paired blocks per client level, 16 observations per level and 48 total, with protocol-level RTT, action completion, and client/server resource metrics. The current harness has no protocol-aware Minecraft client driver or client lifecycle adapter. The new result validator is offline contract validation only. See [network benchmark harness](docs/network-benchmark-harness.md).

**No new multithread or network benchmark has been dispatched.** The live repository Actions variable `MCRT_GUARDIAN_EULA_APPROVED` cannot be read through the connected GitHub interface, and Minecraft workflows must fail closed unless it equals `true` for every run. Never bypass or modify this gate.

**Krypton is user-blocked and is excluded from active suite and mod-variability build profiles on `main`.** Do not reintroduce it without explicit user authorization. See [mod inventory](docs/mod-inventory.md) and [design decisions](docs/design-decisions.md).

## Remaining work

1. Merge and validate the warm-up/parallel/network preparation branch only after CI checks pass.
2. Implement adapter-level 300-second workload warm-up windows and a separate 120-second post-warm-up measurement; preserve cold-start and world-ready timing separately.
3. Implement and validate profile-specific C2ME/Async config overlays, exact effective worker-count checks, per-thread CPU attribution, and direct completed-work counters before launching their 1/2/3/4 campaigns.
4. Implement direct per-dimension and per-region work barriers/fixtures; verify Worldthreader actually runs dimension work in parallel and resolve Fabrolia's Minecraft version mismatch.
5. Implement and exact-version-test a protocol-aware Minecraft client driver and client orchestration before running network capacity tests.
6. Enforce and record actual CPU quota/cpuset preflight. Treat settings above available runner CPU allocation as oversubscription, not scaling.

## Task-specific references and data locations

- Implementation paths, current build/workflow method, tool choices, metrics, and artifact layout: [agent implementation reference](docs/agent-implementation-reference.md).
- Benchmark validity, pairing, and statistics: [benchmark protocol](docs/benchmark-protocol.md).
- Workload setup and process/resource telemetry: [multi-workload protocol](docs/multi-workload-benchmarks.md).
- CPU/thread scaling and candidate designs: [multithreaded protocol](docs/multithreaded-benchmarks.md).
- AI dispatch and local/manual operation: [AI workflow access](docs/ai-workflow-access.md), [GitHub-only readiness](docs/github-only-readiness.md).
- Approval and revocation: [parent/guardian guide](docs/parent-guardian-approval.md).

Curated, versioned reports are committed under `results/`. Raw per-run JSON, logs, schedules, host/build metadata, and generated analysis remain in GitHub Actions artifacts. Server packs and generated worlds are not uploaded. Do not use this file as a substitute for the relevant report when interpreting measured data.
