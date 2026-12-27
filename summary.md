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

## Pending proposal and user constraint

A [single consolidated review proposal](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9) remains unmerged. It adds block-aware drift/resource/work-equivalence diagnostics and expanded parallel-workload designs. Its implementation must not be described as present on `main` until merged and verified.

**Krypton is user-blocked and is excluded from active suite and mod-variability build profiles on `main`.** The exact project/version identity remains in each config's `excluded_candidates` metadata; historical campaign artifacts are unchanged. Do not reintroduce it without explicit user authorization. See [mod inventory](docs/mod-inventory.md) and [design decisions](docs/design-decisions.md).

## Remaining work

1. Resolve the review proposal; verify changes on `main` before treating proposed diagnostics or config exclusions as implemented.
2. Add direct correctness/work counters and completion barriers for chunk completion/persistence, AI/pathfinding, deterministic random-tick state changes, and redstone pulses/updates.
3. Enforce and record actual CPU quota/cpuset preflight; add low-overhead per-thread CPU attribution and worker queue/backlog measurements.
4. Pin and validate each parallel-mod candidate, dependency, configuration, and effective worker-pool size. Pilot workloads long enough to saturate worker pools. Treat worker counts above the runner's actual allocation as oversubscription, not scaling.
5. Keep real-client networking, rendering, integrated-server, and local-hardware tests separate, each with its own workload, correctness checks, and instrumentation.

## Task-specific references and data locations

- Implementation paths, current build/workflow method, tool choices, metrics, and artifact layout: [agent implementation reference](docs/agent-implementation-reference.md).
- Benchmark validity, pairing, and statistics: [benchmark protocol](docs/benchmark-protocol.md).
- Workload setup and process/resource telemetry: [multi-workload protocol](docs/multi-workload-benchmarks.md).
- CPU/thread scaling and candidate designs: [multithreaded protocol](docs/multithreaded-benchmarks.md).
- AI dispatch and local/manual operation: [AI workflow access](docs/ai-workflow-access.md), [GitHub-only readiness](docs/github-only-readiness.md).
- Approval and revocation: [parent/guardian guide](docs/parent-guardian-approval.md).

Curated, versioned reports are committed under `results/`. Raw per-run JSON, logs, schedules, host/build metadata, and generated analysis remain in GitHub Actions artifacts. Server packs and generated worlds are not uploaded. Do not use this file as a substitute for the relevant report when interpreting measured data.
