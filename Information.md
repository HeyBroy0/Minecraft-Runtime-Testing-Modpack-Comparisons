# Minecraft Runtime Testing — Project Context

> Single source of truth for AI agents and contributors.
> Updated: 2026-12-26
> Repository: https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons

## 1. Goal and priorities

Build an automated, reproducible system for comparing Minecraft Fabric runtime performance across optimization mods and configurations. An AI agent should define bounded workloads, prepare configurations, run campaigns, collect and validate telemetry, analyze results, and suggest follow-up tests with minimal supervision.

**Immediate goal:** a useful dedicated-server campaign running entirely on GitHub Actions, without installing the harness or modifying the user's PC.

**Later scope:** isolated local Ryzen testing, integrated-server/singleplayer-to-LAN, real multiplayer, and client rendering.

Measure workload-specific performance and correctness—not just FPS or TPS. A valid optimization makes equivalent work cheaper; apparent gains caused by slower updates, reduced accuracy, omitted work, or changed simulation behavior must be identified.

**North star:** sequential, randomized baseline/candidate server runs from controlled clean states, with reproducible inputs, trustworthy metrics, host metadata, raw artifacts, and paired analysis.

## 2. Target environment and safety constraints

| Item | Target |
|---|---|
| Laptop | HP Pavilion Aero 13-be |
| CPU / memory | AMD Ryzen 7 5800U / 16 GB |
| GPU / OS | Integrated AMD Radeon / Windows 11 Pro (10.0.26300) |
| Minecraft / loader | Fabric, target version 26.3 |
| Launcher | Portable Prism Launcher |
| Eventual use | Singleplayer-to-LAN, about four players |

A supplied Windows screenshot showed VBS, a hypervisor, Hypervisor-enforced Code Integrity, and Kernel DMA Protection enabled. This does not establish that a particular VM/container setup is ready.

- Keep the first proof of concept off the personal PC; use ephemeral GitHub-hosted workers.
- If local tests are added, isolate them from everyday files, apps, and Prism instances. Use a dedicated test directory; avoid broad cleanup paths and arbitrary pull-request code.
- For local Ryzen tests, keep AC power, OEM/Windows power mode, and background activity consistent. Capture effective clocks, temperature, utilization, memory pressure, and thermal state where possible.
- Aim for a few-click workflow: AI selects tests/configurations, runs campaigns unattended, and presents understandable results.
- GitHub-hosted runs can compare configurations within a job, but do not prove performance on the user's Ryzen 7 5800U or guarantee one physical bare-metal host. Record runner image and available hardware metadata.

## 3. Measurement and comparison requirements

### Workloads and metrics

- **Server simulation:** MSPT distribution/percentiles, tick headroom, throughput, entity counts, and CPU. TPS alone hides remaining tick-time headroom.
- **Entities/villagers:** entity ticking, AI/pathfinding, POIs, job sites, and behavior correctness.
- **Blocks/redstone:** scheduled updates, circuits, hoppers, inventories, and block entities; measure update/item throughput and MSPT.
- **Chunks/world generation:** fixed seed and coordinates, generation/loading rate, structures, save behavior, CPU, and memory.
- **Memory/runtime:** heap, allocation rate, GC frequency/duration/pauses, retention, and long-run drift.
- **Networking/multiplayer:** packet throughput, latency, bandwidth, CPU, and tick impact under real client connections when required.
- **Client (later):** FPS, frame-time distribution, 1%/0.1% lows, stutter, CPU/GPU, and memory.
- **Integrated server (later):** client and logical-server performance in the same process.

### Fairness and validity

Use identical Minecraft/Fabric/Java versions, mods/dependencies, settings, worlds, workload definitions, warmup, and measurement windows. Change only the intended mod/configuration and required dependencies.

Start with baseline versus one candidate in the workload it claims to improve. Test combinations only when single-mod results or plausible interactions justify them; do not exhaustively test every combination.

Distinguish lower cost for equivalent work from changes that reduce frequency, fidelity, accuracy, or total work. Measure relevant behavior and correctness alongside performance.

## 4. Existing repository implementation

Inspect source, tests, workflows, and schemas before changing code; this file describes current understanding, not a substitute for inspection.

Current scaffold:
- Workflows: .github/workflows/benchmark-server.yml (manual sequential server campaign) and validate.yml.
- Runtime/configuration: adapters/server.py; configs/server-matrix.json and example-matrix.json.
- Protocol/scheduling: docs/benchmark-protocol.md; scripts/schedule.py and run-schedule.py.
- Metadata/analysis/validation: scripts/host-info.py, analyze.py, and validate_matrix.py.
- Tests cover scheduling, analysis, adapter behavior, and matrix validation.

Implemented behavior:
- Seeded randomized blocks; each configuration runs once per block.
- One sequential workflow job invokes the adapter for all scheduled runs.
- Adapter downloads a server-pack archive, checks SHA-256, extracts a fresh copy per run, starts the server, waits for readiness, sends commands, parses configured metrics, saves logs/results, and shuts down.
- Extraction rejects path traversal and archive links.
- Host fingerprint captures available OS, architecture, CPU/logical CPU, memory, Java/Python, and GitHub runner data.
- Analysis reports sample counts, medians, MAD, min/max, and candidate-minus-baseline differences paired by block.
- Matrix validation checks structure, unique IDs, baseline references, archive URL/checksum shape, commands, and metric regex capture groups.
- Manual workflow validates inputs, generates/runs the schedule, analyzes results, and uploads artifacts (currently 90-day retention).

Limitations:
- The server matrix is a template: example.invalid URLs and zero checksums are not campaign-ready.
- tick-sprint is a smoke test, not a representative entity, villager, redstone, hopper, chunk, memory, or networking benchmark.
- Metric regexes need verification against real output from the exact server/version.
- The adapter expects complete server-pack archives and console commands; it does not resolve arbitrary mod dependencies or build packs from Modrinth/CurseForge.
- Host fingerprinting is not continuous telemetry; temperature, effective clocks, power, throttling, and timestamp-aligned metrics remain to be added.
- Spark, Carpet, MineBench, HeadlessMC/MC-Runtime-Test, and client benchmark tools are candidates, not established integrations.
- Startup or smoke-test success does not establish benchmark validity.

The workflow currently uses Ubuntu 24.04, Python 3.12, and Temurin Java (default input 25). Verify Java compatibility against the exact Minecraft/server distribution; the input is configurable, not universal.

## 5. Existing tooling and adoption decision

Do not recreate a launcher, benchmark engine, scenario framework, profiler, or metrics system when a maintained tool can provide it. This repository should own experiment definitions, campaign orchestration, project-specific validation, result collection, and analysis.

### Candidates to evaluate

| Tool | Useful role | Fit and caveats |
|---|---|---|
| **Mc-benchmark** — https://github.com/rocky59487/Mc-benchmark | Broad client/server benchmark framework: scenarios, repeated/randomized blocks, statistics, mod resolution, headless runs, preflight, exports, Fabric/Paper adapters. | **First candidate to evaluate.** Closest overall match. The Fabric adapter inspected targeted MC 1.21.1, not target 26.3; experimental and not proven on GitHub Actions. Initial inspection noted Apache-2.0; reconfirm license and obligations at the pinned revision. Not approved for adoption. |
| **mc-bench** — https://github.com/NONPLAYT/mc-bench | Server setup, repeatable entity/chunk workloads, SoulFire CLI bot load, build hashes, per-tick metrics. | Paper-family focus, not a direct Fabric benchmark. Use for workload and stress-methodology ideas. |
| **MCMark** — https://github.com/Camawama/MCMark | Standardized warm-up, idle, chunk, entity, item, redstone, fluid, and client-rendering scenarios. | Inspected version targeted Forge 1.20.1. Reference scenario design; not a direct Fabric integration. |
| **swagbench-forge** — https://github.com/swagsystems/swagbench-forge | Deterministic dedicated-server workloads, tick/subsystem timing, JSON reports, GC/host-pressure considerations. | Forge 1.18.2. Reference measurement/reporting design, not a drop-in solution. |
| **mc-server-benchmark** — https://github.com/Aero-Seira/mc-server-benchmark | Experimental vanilla/Fabric server tests for entities, block updates, chunk generation/storage/save, probes, and optional Java Flight Recorder. | Inspected Fabric support targeted MC 1.21.1. Experimental; inspect selectively for instrumentation and report design. |
| **MC-Runtime-Test / HeadlessMC** — https://github.com/headlesshq/mc-runtime-test and https://github.com/headlesshq/headlessmc | Headless Minecraft client execution, launch/version management, automated game tests in CI. | Inspected action advertised MC 26.1–26.3 across loaders including Fabric. Useful for client startup/functional tests, not server performance or load generation. Recheck current support. |
| **fabric-performance-benchmark-lab** — https://github.com/Sploosh4/fabric-performance-benchmark-lab | Windows client FPS/frame-time measurements and control/candidate/control comparisons. | Windows/GPU-oriented; future local client reference, not Linux hosted-server benchmarking. |

### Existing research tools

- **Spark** — https://spark.lucko.me/: profiler for CPU, tick, and memory diagnosis; not a scheduler or workload generator. Verify Fabric/version support and profile export.
- **Fabric Carpet** — https://github.com/gnembon/fabric-carpet: useful technical commands and repeatable world/workload setup. Simulated entities do not replace real client connections.
- **MineBench:** possible client benchmark with JVM-triggered runs and JSON/CSV; exact project/interface, versions, and CI suitability remain unverified.
- **BenchBurner** — https://modrinth.com/mod/benchburner/: prior notes described FPS/frame-time, 1%/0.1% lows, hardware/RAM telemetry, CSV, and a bundled test world; keybinds and MC 26.3 support need verification.
- **Prism Launcher** — https://prismlauncher.org/: user's current portable launcher and eventual local-client context.

### Responsibility split

**Upstream tools should provide**, where compatible: Minecraft installation/version resolution, benchmark execution/scenarios, profiling/low-level metrics, headless client execution, and automated game tests.

**This repository should provide:** curated Fabric mod/configuration constraints; experiment definitions and campaign scheduling; a thin Actions workflow; runner/environment metadata; reproducible world/config inputs; result storage/comparison; project-specific analysis; and validity/limitation records.

### Adoption gates

1. Inspect maintenance, dependencies, license, contribution model, and exact revision; pin a release or commit.
2. Prove exact target Minecraft 26.3 + Fabric compatibility and candidate-mod resolution. Support for another version is not evidence.
3. Run preflight and one short scenario on the intended GitHub-hosted runner.
4. Repeat identical configurations; inspect warm-up, variance, metadata, and inconclusive/noise handling.
5. Measure profiler/probe overhead and keep instrumentation consistent.
6. Prefer a pinned upstream dependency; fork only for essential changes; reuse components only when integration and licensing permit.
7. Retire custom launcher/runner/metrics code once an upstream path is proven.

**Current decision:** evaluate Mc-benchmark first, but do not adopt it until its version mismatch and Actions behavior are resolved. Use mc-bench for workload ideas; MCMark and swagbench-forge for scenarios/measurement; mc-server-benchmark for experimental Fabric instrumentation; MC-Runtime-Test/HeadlessMC for headless functional testing; Spark for diagnosis. No Minecraft 26.3 benchmark has yet been completed in this evaluation. Passing current Python/workflow validation does not validate upstream tools or a real Minecraft run.

## 6. Campaign protocol

### Randomized blocks

A block contains one run of every configuration in seeded randomized order. Baseline plus three candidates over five repetitions means five blocks and 20 runs. This distributes configurations across changing clocks, temperatures, and background load better than running all baseline trials first. Save seed, block, position, and timestamps. Randomization reduces order bias; it does not remove thermal effects or guarantee physical-host identity.

Run all configurations sequentially in one Actions job; avoid concurrent benchmark jobs on the same worker. A later workflow run may receive another runner.

### Pin and record

- Minecraft, Fabric, Java, and server distribution versions.
- Mod names/versions/JAR hashes, dependencies, and configuration hashes.
- Trusted HTTPS server-pack URL and archive SHA-256.
- World snapshot/hash, seed, coordinates, and workload setup.
- Commands, warmup, measurement duration, settling/cooldown rule, and stop conditions.
- Runner/host metadata and available time-aligned telemetry.

A checksum verifies archive identity, not safety; use trusted sources. Decide whether startup/cache state is part of the experiment. Reset/extract fresh state where required. For sustained tests, thermal steady state may be the target; for transient tests, define a consistent settling rule.

### Validity and analysis

Predeclare rules for crashes, incomplete setup, missing metrics, failed chunk loading, throttling, and significant background activity. Preserve invalid runs and reasons; never silently discard inconvenient observations. Keep raw output.

For each metric/configuration report valid n, invalid/missing counts and reasons, median, MAD, min/max, and paired candidate-minus-baseline differences by block. Include absolute values and meaningful percentages. Add confidence intervals only when sample size and independence justify them; samples from one Minecraft process are not independent process repetitions. Report MSPT distributions/percentiles and throughput, not TPS alone. Conclusions apply only to tested workloads.

## 7. Server test suites

| Priority | Workload | Main measures | Candidate areas |
|---:|---|---|---|
| 1 | Dense entities, ticking, AI/pathfinding | MSPT/tick percentiles, entity counts, CPU, throughput | Async, entity/tick optimizations, Lithium-related changes |
| 2 | Fixed villager population, POIs, jobs, activity | MSPT, pathfinding cost, behavior | AI/pathfinding |
| 3 | Redstone, scheduled updates, hoppers, inventories, block entities | MSPT, update/item throughput, CPU | Alternate Current, Performance Core, block-entity optimizers |
| 4 | Fixed-seed chunk generation/loading and structures | Chunks/sec, generation time, MSPT, CPU, memory | C2ME, Fast Noise, Noisium, structure optimizers, SeamlessChunks |
| 5 | Fixed-heap memory/GC and sustained load | Heap, allocations, GC pauses, memory trend, MSPT drift | FerriteCore, ModernFix, runtime changes |
| 6 | Repeatable packet workload and connected clients | Throughput, latency, bandwidth, CPU, tick impact | Krypton, PulseNet |
| 7 | Multiple real clients with defined actions | Server MSPT, network and per-player impact | Network/simulation candidates |

Carpet-generated entities are useful controlled workloads, not substitutes for four real players. Genuine multiplayer tests need separate client connections. Each scenario requires deterministic setup, workload, warmup, measurement window, metrics, and correctness/validity checks.

## 8. Mod inventory and research candidates

This records the supplied pack and research leads, not proof of installation or Fabric 26.3 compatibility. Classify each mod as client/server/both before building dedicated-server archives.

**Supplied/current or planned pack:** Animatica Refabricated, Anvian's Lib, AppleSkin, BadOptimizations, Balm, Better Mount HUD, BetterF3, BetterGrassify, BetterResolution, Boat Item View, CC: Tweaked, Cape Provider, Cherished Worlds, Client Tweaks, Cloth Config, Clumps, C2ME, Config Manager, Continuity, Controlling, Crawl, Don't Hide My Items!, Dynamic FPS, Entity Model Features, Entity Texture Features, EntityCulling, Fabric API, Fabric Language Kotlin, Fast Noise, FastQuit, FerriteCore, Freelook, FrozenLib, Fzzy Config, ImmediatelyFast, Inventory HUD+, Ixeris, Jade, LambDynamicLights, Lithium, Living Horizon, Main Menu Credits, Mod Menu, More Chat History, Mount Opacity, Mounts Stay Still, Mouse Tweaks, ModernFix, Not Enough Crashes, OptiGUI, Optimized Cushions, Optimized Block Entities, Particle Core, Placeholder API, Quick Skin, RailOptimization, Reese's Sodium Options, Renice Shot, ScalableLux, Searchables, Shulker Box Tooltip, Simple Movable Block Entities, Simple Silky Touch, Sodium, Sodium Extra, Sodium Extra Information, Sodium Shadowy Path Blocks, Trade Cycling, Villager Inventory Plugin, Voxy, Voxy Extra, Voxy Seam Fix, Voxy Snow, Water & Ice Fix, Voxygen, YetAnotherConfigLib, ZConfig, Zoomify, disable front camera, and e4mc.

**Optimization candidates / questions:**
- Alternate Current — redstone update throughput and behavior equivalence.
- Async — experimental entity/random-tick multithreading; verify parallelized work, synchronization, and correctness.
- Chunky — pre-generation; separate preparation time from runtime generation.
- Gluon, Immersive Optimization, Scalable, Sepals — establish exact mechanism, workload, loader/version, and behavior before testing.
- Krypton, PulseNet — networking; measure CPU, latency, and throughput with connected clients.
- Performance Core — determine effects on chunks, hoppers, and steady-state gameplay versus loading.
- SeamlessChunks — identify chunk delivery/worker scheduling and overlap.
- ServerCore — establish whether it lowers cost for equivalent work or changes frequency/fidelity.
- SiliciumX — separate claimed CPU, memory, and rendering optimizations; identify client/server scope and mechanism.
- Spark — diagnostic profiler, not an optimization.
- Three Dash Structure Optimizer / Structure Layout Optimizer — structure generation; lower priority if vanilla structures are not a target.
- TickWeave — clarify entity/block-entity calculation changes.
- Worldthreader — parallel dimension ticking; evaluate synchronization, correctness, throughput, and stability.
- C2ME OpenCL addon, Noisium Forked — experimental chunk/noise acceleration.
- Skein — parallel ticking; prior notes indicated Forge/NeoForge orientation.
- Threadcore — region-based parallel ticking; prior notes indicated older MC targets.
- Fabrolia — identify exact project, architecture, loader/version, and related region/parallel-ticking work before evaluation.

**Initial priorities:** investigate Krypton, Worldthreader, and PulseNet as likely additions; high interest in Alternate Current, Async, SeamlessChunks, SiliciumX, and Fabrolia. Explain/verify Performance Core, TickWeave, ServerCore, and SiliciumX mechanisms. Three Dash Structure Optimizer is lower priority because vanilla structures are not a major target. Spark is for diagnosis.

Before any candidate enters a test matrix, record canonical URL, release/version, JAR hash, Minecraft/loader support evidence, runtime side, dependencies/conflicts, changed behavior, configuration, and target workload.

## 9. Architecture, results, and AI behavior

Proposed flow:
1. AI/test controller proposes a hypothesis and bounded campaign.
2. Declarative matrix defines versions, mod hashes, configs, worlds, commands, metrics, and validity rules.
3. Seeded scheduler creates randomized blocks.
4. Launcher/server adapter creates clean instances and controls Minecraft.
5. Workload controller uses Carpet, GameTests, scripted clients, or deterministic commands.
6. Spark/JVM/host collectors provide diagnostics and telemetry.
7. Collector saves JSON/CSV, logs, profiles, metadata, and validity flags.
8. Analyzer/reporter calculates paired statistics and evidence-based conclusions.

Each run should retain run/config/scenario IDs; block/position/seed; timestamps; validity/failure reason; game/loader/Java versions; mod/config/world/archive hashes; commands and durations; host metadata; metrics; logs/crash reports; and profiler output.

Campaign reports should include sample/invalid counts and reasons, median/MAD/min/max, paired block differences, absolute and percentage changes, justified confidence intervals, environmental flags, correctness changes, limitations, and next experiments. Preserve raw data as evidence; analysis is derived. Keep code, schemas, test definitions, and docs in Git; store large raw campaigns as Actions artifacts. Validate matrices before consuming runner time.

AI reports must separate **observations**, **interpretations**, **hypotheses**, and **recommendations**. Never invent compatibility, metrics, or successful runs. Ask before costly, destructive, security-sensitive, or out-of-scope operations.

## 10. Roadmap

1. **GitHub-only proof of concept:** trusted baseline/candidate archives, real checksums, Java compatibility, working matrix/readiness/metric patterns, small sequential campaign, artifact and runner-metadata review.
2. **Representative server workloads:** entity/villager, redstone/hopper/block entities, deterministic chunks, memory/GC, long-duration stability, and real-client networking.
3. **Diagnostics and AI:** continuous telemetry, Spark capture/export, strict schemas, bounded agent-authored campaigns, validation, analysis, and follow-up suggestions.
4. **Isolated Windows runner:** safe file boundaries and Ryzen-specific telemetry after the hosted proof of concept.
5. **Client/integrated/multiplayer:** evaluate MineBench/BenchBurner, automate clients, add frame-time and integrated-server tests, then multi-client LAN workloads.

## 11. Agent operating rules

- Read this file, then inspect current code, tests, workflows, and schemas.
- Repository implementation is authoritative for what exists.
- Label features as implemented, planned, candidate, or unverified.
- Recheck upstream documentation for exact Minecraft/Fabric/Java versions before integration.
- Prefer single-mod, workload-specific tests before combinations.
- Pin inputs, preserve raw data, and make schedules reproducible.
- Do not claim causation from noisy or insufficient samples.
- Keep the initial campaign GitHub-only and dedicated-server-side.
- Treat archives and startup commands as executable input: use trusted sources, HTTPS, hashes, and minimal permissions.
- Keep secrets out of tracked configs and artifacts.
- Run validation/tests after changes and report only what actually passed.

## 12. References

- Repository: https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons
- Mc-benchmark: https://github.com/rocky59487/Mc-benchmark
- mc-bench: https://github.com/NONPLAYT/mc-bench
- MCMark: https://github.com/Camawama/MCMark
- swagbench-forge: https://github.com/swagsystems/swagbench-forge
- mc-server-benchmark: https://github.com/Aero-Seira/mc-server-benchmark
- MC-Runtime-Test: https://github.com/headlesshq/mc-runtime-test
- HeadlessMC: https://github.com/headlesshq/headlessmc
- Spark: https://spark.lucko.me/
- Fabric Carpet: https://github.com/gnembon/fabric-carpet
- BenchBurner: https://modrinth.com/mod/benchburner/
- Prism Launcher: https://prismlauncher.org/

**Update policy:** When asked to write a summary, do not overwrite this file; create a separate incremental context/decision file. Merge and update this file only when explicitly asked to compare/merge. After a merge, this file is the canonical source; avoid maintaining duplicate summaries.
