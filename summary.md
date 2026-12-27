# Consolidated Project Status and Reference Index

**Status checked:** 2026-12-27 UTC  
**Canonical branch:** main  
**Purpose:** detailed progress, evidence, and backlog. For default AI context, start with [Information.md](Information.md); load this file only for progress or evidence tasks.

**Latest activity:** reliability study [#52058007471](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52058007471) completed 108/108 observations. Corrected redstone setup retest [#52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624) completed 99/99 observations with all declared setup/work checks passing. See [reliability report](results/reliability-study-2026-12-27.md) and the current [runner/workload analysis](results/runner-drift-and-workload-analysis-2026-12-27.md).

## Executive status

The repository has progressed from a schedule/adapter scaffold to a working GitHub-hosted Fabric 26.3 dedicated-server benchmark pipeline. It builds matched server packs from pinned configuration, creates isolated observations in seeded randomized blocks, runs every arm sequentially on one worker, collects structured process telemetry, and produces workload-separated paired analysis.

**Campaign execution evidence:** four three-arm campaigns completed, with 90 observations carrying the legacy adapter-valid flag: two tick-sprint campaigns (9 observations each) and two four-workload campaigns (36 observations each). A post-hoc log audit found all historical redstone placements failed because their positions were not loaded; those 18 redstone rows did not perform the intended workload and are not valid redstone evidence. The legacy villager runs did summon 36 villagers each, but their spread selector returned no entities (the summons were already at fixed grid positions). The updated harness validates setup counts before marking new observations valid. Campaigns ran on different hosted CPU models, so compare each candidate only against its own campaign baseline.

**Current activity:** the 11-configuration mod sweep completed tick-sprint and entity-AI with 396/396 successful observations and work-equivalence checks in each; results are in [the variability screen](results/mod-variability-screen-2026-12-27.md). The chunk-generation sweep [#52062424986](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062424986), corrected redstone retry [#52078729955](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078729955), and standard comparisons [#52078735696](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078735696) and [#52078739089](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52078739089) are complete. The 99-observation corrected redstone smoke retest also passed; see the raw Actions artifact and setup/work check audit. The original redstone setup failure is documented in [the diagnosis](results/redstone-setup-failure-2026-12-27.md). The network harness remains a design document, not an implementation; client rendering, integrated-server behavior, real-client networking, and local Ryzen performance are not yet measured.

## Completed campaign record

| Comparison | Scope | Planned / valid | Actions run and report |
|---|---|---:|---|
| Baseline vs Lithium vs Gluon | Tick-sprint; 3 blocks | 9 / 9 | [52017690611](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52017690611) · [results](results/benchmark-results-2026-12-26.md) |
| Baseline-suite vs server suite vs Gluon | Tick-sprint; 3 blocks | 9 / 9 | [52017694546](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52017694546) · [results](results/benchmark-results-2026-12-26.md) |
| Baseline vs Lithium vs Gluon | Tick-sprint, entity AI, redstone clock, chunk generation; 3 blocks | 36 / 36 | [52021082895](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021082895) · [results](results/benchmark-results-2026-12-26-multi-workload.md) |
| Baseline-suite vs server suite vs Gluon | Tick-sprint, entity AI, redstone clock, chunk generation; 3 blocks | 36 / 36 legacy-valid rows; historical redstone excluded | [52021085575](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52021085575) · [results](results/benchmark-results-2026-12-26-multi-workload.md) |
| Individual-mod sweep: tick-sprint | 11 configs × 3 tick lengths × 12 blocks | 396 / 396; audit 396/396 | [52062417376](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062417376) · [screen](results/mod-variability-screen-2026-12-27.md) |
| Individual-mod sweep: entity-AI | 11 configs × 3 tick lengths × 12 blocks | 396 / 396; audit 396/396 | [52062419764](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52062419764) · [screen](results/mod-variability-screen-2026-12-27.md) |

The detailed reports contain per-block changes, per-configuration statistics, workload definitions, runner context, and raw-artifact links. Three blocks per workload are preliminary evidence; entity-AI and some baseline measurements are notably variable. Do not turn these campaigns into a universal mod ranking or compare their absolute timings across different host CPUs.

## Implementation status

| Component | Current state |
|---|---|
| Fabric pack builder | Implemented for pinned Minecraft 26.3 / Fabric Loader 0.20.1 / Java 25 campaign definitions; generates matched packs and a runtime matrix on the temporary runner. |
| Server workloads | Four selectable dedicated-server workloads: tick-sprint, entity-ai, redstone-clock, chunk-generation. Current matrix verifies 36 villager summons, 24 observer placements after preloading chunks, and 225 force-loaded chunks. |
| Scheduler and runner | Deterministic seeded randomized blocks; one fresh server process/state per observation; sequential execution on one worker. |
| Server adapter | Startup/readiness, setup acknowledgement counters, required work-count assertions, measured commands, raw JSON/log output, archive SHA-256 checks, safe extraction, process shutdown. |
| Telemetry | Timing stages, integer TPS and derived MSPT, process-tree CPU/RSS/thread/page-fault/context-switch/I/O counters, persisted-chunk accounting, host fingerprint. |
| Analysis and reporting | Valid/invalid counts, paired block differences, block-order drift, elapsed-time slopes, run-position effect, block autocorrelation, host-resource changes/associations, work-equivalence signatures, and separate BH q-value families in JSON/Markdown artifacts. |
| Profiling | Optional JFR diagnostics; disabled by default for primary comparisons. |
| Validation | Python compilation, matrix validation, sample scheduling, and unittest suite run by GitHub Actions. |
| Benchmark dispatch | Local GitHub CLI campaign launcher added; defaults to six-block corrected redstone retest and can select any workload subset. |
| Reliability study | 108-run tick-sprint length/block-count study completed successfully; expanded individual-mod screen has tick-sprint and entity-AI completed (396/396 each), chunk-generation in progress, corrected redstone rerun in progress. See [variability screen](results/mod-variability-screen-2026-12-27.md) and [redstone diagnosis](results/redstone-setup-failure-2026-12-27.md). |
| Real-client networking | Contract and protocol design only; driver is not bundled or implemented. |
| Client/integrated/local testing | Future scope; no established renderer or Ryzen measurement runner. |

## Execution and data locations

Post-dispatch main validation [run #162](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52059615805) passed after the AI-dispatch workflow was merged. The reliability benchmark run above is complete; see the linked report and artifact.

- Recommended build-and-benchmark workflow: .github/workflows/build-and-benchmark-server.yml.
- Legacy archive-based workflow: .github/workflows/benchmark-server.yml. The checked-in archive matrix is a template with placeholder URLs/checksums and is not ready for an actual archive campaign.
- Reliability workflow: .github/workflows/reliability-study.yml.
- Validation workflow: .github/workflows/validate.yml.
- Runtime output is generated under results/ and build/server-packs/ on the ephemeral runner. This repository's results/ folder stores curated Markdown reports; raw run bundles remain Actions artifacts.
- Actions artifacts retain schedules, raw JSON, logs, host fingerprint, analysis, work-equivalence reports, optional JFR, and build metadata for 90 days. Pack binaries and generated worlds are not uploaded.
- Every benchmark workflow checks the live MCRT_GUARDIAN_EULA_APPROVED=true repository variable on each run, after a parent/legal guardian has reviewed the applicable terms and authorized the activity. See [the approval guide](docs/parent-guardian-approval.md).

For exact path responsibilities, artifact contents, metric definitions, and workflow behavior, use [Agent implementation reference](docs/agent-implementation-reference.md).

**Latest reanalysis:** the completed tick-sprint, entity-AI, and chunk-generation mod screens each have 396/396 valid observations and work-equivalence checks. Chunk-work proxies were constant across all 396 observations (225 force-loaded; 1,152 newly occupied Anvil region-table entries). Entity-AI verifies 36 summons but does not yet verify positions or AI decisions. A common-mode block trend appears in 10k tick-sprint and 10k chunk-generation; see [runner/workload analysis](results/runner-drift-and-workload-analysis-2026-12-27.md). The redstone retry had 395/396 valid observations; its only invalid log contains all 24 successful placements but hit the fixed five-second acknowledgement race. PR #6 has merged the wait-for-acknowledgements fix and cgroup telemetry. The 99-observation smoke retest [#52120432624](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/actions/runs/52120432624) completed successfully: 99/99 valid records, 24 observer placements, 25 force-loaded chunks, and all requested synthetic ticks acknowledged. The persisted-region delta is constant at 432 but remains a coarse disk-layout proxy, not a direct pulse counter.

## Task-scoped reference map

| Topic | Canonical reference |
|---|---|
| Randomization, pairing, validity, statistics | [Benchmark protocol](docs/benchmark-protocol.md) |
| Runner drift, cgroup telemetry, main-thread pressure, C2ME/Async/Worldthreader/Fabrolia scaling | [Multithreaded benchmarks](docs/multithreaded-benchmarks.md) |\n| Automated drift/time/autocorrelation/host analysis and false-discovery controls | [Benchmark analysis](docs/benchmark-analysis.md) |
| Actions billing, per-job limits, graceful stop, partial-run recovery | [GitHub Actions runtime](docs/github-actions-runtime.md) |
| Workload selector, four scenarios, telemetry, JFR, reliability experiment | [Multi-workload protocol](docs/multi-workload-benchmarks.md) |
| Exact candidate pins and Gluon replacement scope | [Gluon comparison scope](docs/gluon-comparison-scope.md) |
| Four-workload measured results | [Multi-workload results](results/benchmark-results-2026-12-26-multi-workload.md) |
| Runner drift and work-equivalence analysis | [2026-12-27 runner analysis](results/runner-drift-and-workload-analysis-2026-12-27.md) |
| Initial tick-sprint campaign results | [Tick-sprint results](results/benchmark-results-2026-12-26.md) |
| Mod pack inventory and research candidates | [Mod inventory](docs/mod-inventory.md) |
| Future workloads, local machine, client/integrated/server scope | [Future testing scope](docs/future-testing-scope.md) |
| Real-client protocol-aware network driver contract | [Network benchmark harness](docs/network-benchmark-harness.md) |
| Current GitHub-only setup and readiness | [GitHub-only readiness](docs/github-only-readiness.md) |
| Parent/guardian EULA approval and revocation | [Approval guide](docs/parent-guardian-approval.md) |

## Workload correctness findings

Post-hoc inspection of the prior multi-workload logs found that the historical redstone setup failed: every observer placement returned “That position is not loaded.” Those rows measured the tick sprint without the intended redstone circuit. The villager scenario logged 36 successful summons, but its subsequent spread selector matched no entities; the fixed grid of summon coordinates was already populated. The current matrices force-load the redstone placement area, remove the ineffective spread command, and assert setup acknowledgement counts. A new automatic work-equivalence audit is attached to benchmark artifacts.

The standard campaign launcher is `scripts/dispatch-benchmark.py`. Krypton is user-blocked and retained under `excluded_candidates` in `configs/server-build-suite.json`; do not rediscover it as an active candidate. The diagnostic analysis is automatically attached to generated JSON and Markdown report artifacts. The 1/2/4/8/16 thread matrix remains planned and must pass cpuset/quota preflight before launch.  it defaults to a six-block corrected redstone retest. The reliability dispatcher is `scripts/dispatch-reliability-study.py`. Both use the local authenticated GitHub CLI session and do not bypass the approval gate.


1. Complete chunk-generation and corrected redstone campaigns; validate raw observations and work-equivalence before interpretation.
2. Complete the two ordinary Lithium/Gluon and suite/Gluon all-workload comparisons.
3. Add direct tick-duration percentiles and direct workload counters for AI/pathfinding, redstone updates, and timed chunk generation.
4. Test omitted server-side candidates (notably C2ME, RailOptimization, and Optimized Block Entities) only after exact mod build/version pins are available.
5. Implement real-client networking only after a pinned protocol-aware driver completes a full Minecraft 26.3 login/play session and passes integration tests.
6. Treat Voxy rendering, integrated-server behavior, and local Ryzen performance as separate test classes with their own isolation, telemetry, and correctness requirements.

Do not expand scope by adding many mods or tool dependencies before the workload, metric, compatibility evidence, and correctness check are defined.
