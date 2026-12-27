# Project status and evidence

**Checked:** 2026-12-27 UTC · **Branch:** `main`  
**Purpose:** detailed progress, measured evidence, current proposals, and backlog. For default AI context use [Information.md](Information.md).

## Current status

The Minecraft 26.3 / Fabric Loader 0.20.1 / Java 25 dedicated-server pipeline builds matched packs, schedules seeded randomized paired blocks, runs fresh isolated server processes sequentially on one hosted worker, validates declared setup/work, captures process and cgroup telemetry, and produces workload-separated analysis.

| Area | State |
|---|---|
| Pack building, scheduler, adapter, four server workloads | Implemented and exercised on GitHub-hosted runners. |
| Setup validation | Implemented; redstone acknowledgement race fixed in merged [PR #6](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/6). |
| Process/cgroup telemetry | Process-tree CPU/RSS/thread/I/O counters and cgroup-v2 CPU quota/cpuset, throttling, pressure, and memory-event telemetry implemented. |
| Analysis/reporting | Paired analysis and reports implemented. Expanded automatic drift/resource/work-equivalence diagnostics are in open [PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9), not on `main`. |
| AI campaign dispatch | Validated push-request route implemented. A request branch/file launches a real workflow. |
| Multithreaded mod scaling | Design only; no scaling campaign launched. |
| Real-client networking, rendering, integrated server, local Ryzen/Windows | Not implemented or measured. |

## Verified campaign evidence

| Evidence | Actions run | Result and limitation |
|---|---:|---|
| Tick-count/block-count reliability study | [#52058007471](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471) | 108/108 observations and work-equivalence checks passed. [Report](results/reliability-study-2026-12-27.md) |
| 11-configuration tick-sprint screen | [#52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) | 396/396 observations and declared work checks passed. |
| 11-configuration entity-AI screen | [#52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) | 396/396 observations and summon-count checks passed; AI decisions/pathfinding are not directly counted. |
| 11-configuration chunk-generation screen | [#52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986) | 396/396 observations and declared work checks passed; force-load and persisted-region counts are proxies, not timed chunk-completion counters. |
| Corrected redstone retry | [#52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955) | 395/396 valid; one setup-acknowledgement collection timeout before PR #6. |
| Follow-up redstone setup smoke | [#52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624) | 99/99 valid; 24 observer-placement acknowledgements, 25-chunk force-load acknowledgement, and requested synthetic ticks passed. Does **not** directly count pulses or redstone updates. |

Two earlier three-arm campaigns covered tick-sprint only (9 observations each); two later four-workload comparisons covered 36 observations each. Their historical redstone rows are not valid evidence because observer positions were unloaded. The later Lithium-vs-Gluon comparison [#52078735696](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696) had 27/36 valid rows because its nine redstone observations hit the old acknowledgement race; the server-suite-vs-Gluon comparison [#52078739089](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089) completed 36/36. See [results index](results/README.md) and the individual reports.

## Interpretation constraints and findings

- Compare arms only within the same campaign/host. Hosted CPU models differ; absolute results across runners are not directly comparable.
- The 11-configuration tick-sprint, entity-AI, and chunk-generation screens each completed 12 randomized blocks at three sprint lengths (10k/25k/50k). Longer sprints improved median throughput in all three, but do not convert these observations into a universal mod ranking.
- A post-hoc analysis found common-mode temporal trends for 10k tick-sprint (Kendall tau 0.576, BH q 0.039) and 10k chunk generation (tau 0.758, q 0.0022). The cause is unknown; JIT/warm-up, host contention, frequency/power state, GC, filesystem caching, and quota pressure are hypotheses, not established causes. See [runner/workload analysis](results/runner-drift-and-workload-analysis-2026-12-27.md).
- Hosted jobs exposed four logical CPUs. Process-tree CPU/wall ratios were about 2.4–3.1 core-equivalents; this proves aggregate multi-CPU process activity, not per-thread utilization or Minecraft Server-thread load.
- Entity workload counts verify 36 villager summons, not AI decisions or pathfinding. Redstone checks verify placement/force-load/tick acknowledgements, not pulse counts. Chunk force-load acknowledgements and Anvil region-table deltas are coarse proxies, not direct in-interval completion counts.
- The randomized block—not ticks, JFR samples, or thread samples—is the independent repetition unit. Do not drop late blocks merely to narrow uncertainty.

## Open proposal: PR #9

[PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9) is open against `main` (head `68599288d6002bdab68817c37b5f012e50d90e13`, 3 commits, 11 files; 575 additions / 101 deletions at last check). Its validation workflow [#52126981709](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52126981709) passed. It is **not merged**; do not describe its implementation or configuration changes as present on `main`.

The proposal adds automatic block-order/time/position/autocorrelation diagnostics, host-resource summaries and exploratory associations, and a declared-work audit that distinguishes passed, failed, and unverified checks. Its inferential safeguards include preselecting one primary metric per workload, requiring at least eight complete randomized blocks, deterministic permutation tests, block-level bootstrap intervals, and Benjamini–Hochberg correction within named diagnostic families. Resource associations are exploratory, not causal. The PR also proposes isolated workload designs for C2ME, Async, Worldthreader, Fabrolia, and ScalableLux plus verified CPU-allocation preflight for worker scaling. See [multithreaded protocol](docs/multithreaded-benchmarks.md) for the task-level design details.

**Krypton is user-blocked.** PR #9 removes its active server-suite entry and retains its pin as excluded/blocked metadata. Until that change is merged, the checked-in `configs/server-build-suite.json` still contains the old Krypton pin; do not dispatch that profile or reintroduce Krypton.

## Remaining work

1. Review and merge PR #9 only after its code, statistical safeguards, and exclusion behavior are checked.
2. After merge, run the automated diagnostics against representative archived artifacts and compare them with the existing post-hoc report.
3. Implement direct physical-work counters/completion barriers: chunk completion and persistence, AI/pathfinding work, deterministic random-tick state changes, and redstone pulses/updates.
4. Enforce measured cgroup CPU quota/cpuset preflight in the runner; add low-overhead per-thread CPU and queue/backlog accounting.
5. Pin exact candidate artifacts/dependencies/configs, verify effective worker-pool sizes, and pilot long enough to saturate the pool. On a 4-vCPU runner, 1/2/4 are CPU-backed scaling points; 8/16 are oversubscription tests only. True 8/16-vCPU scaling needs matching allocations.
6. Keep networking, client rendering, integrated-server, and local-hardware testing as separate classes with their own correctness and instrumentation.

## Task references and data locations

- Implementation/source paths, workflow distinctions, artifact schema, metric definitions, and tool adoption: [agent implementation reference](docs/agent-implementation-reference.md).
- Randomization and statistical unit: [benchmark protocol](docs/benchmark-protocol.md).
- Workload setup, process telemetry, JFR, and reliability design: [multi-workload protocol](docs/multi-workload-benchmarks.md).
- Worker scaling, candidate-specific designs, and CPU instrumentation: [multithreaded protocol](docs/multithreaded-benchmarks.md).
- AI push-request dispatch versus local/manual execution: [AI workflow access](docs/ai-workflow-access.md) and [GitHub-only readiness](docs/github-only-readiness.md).
- Approval and revocation: [parent/guardian guide](docs/parent-guardian-approval.md).
- Curated reports are committed under `results/`; raw per-run JSON, logs, schedules, host/build metadata, and analysis are Actions artifacts (90-day retention). Server packs and generated worlds are not uploaded.
