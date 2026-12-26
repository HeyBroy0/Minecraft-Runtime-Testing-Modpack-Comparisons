# Minecraft Runtime Testing — Project Information

> Concise project context for AI agents and contributors.  
> Updated: 2026-12-26  
> Repository: https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons
#### Update: When asked to write a summary do not overwrite or change this file instead create a new file with any additional important project context or decision changes. The several files will be compared and merged to ultimately produce an updated version of this file. Do not create a PR for changing this file just create a new file in the repository or if asked to merge them and comparison was done then this file can be changed.

## 1. Purpose and desired outcome

Build an automated, reproducible testing system for comparing Minecraft Fabric runtime performance across optimization mods and configurations.

The system should let an AI agent help define workloads, prepare test configurations, run benchmark campaigns, collect telemetry, validate results, analyze differences, and recommend follow-up tests. Once configured, campaigns should require little supervision.

**Immediate priority:** run the first useful tests entirely on GitHub Actions, without installing the harness or changing files on the user's personal PC.

**Long-term scope:** dedicated-server benchmarks first; then integrated-server/singleplayer-to-LAN and client rendering benchmarks.

The goal is not simply to collect FPS or TPS. It is to determine which changes improve which workloads, by how much, with what variability, and whether any apparent gain comes from reducing or changing game behavior rather than making equivalent work more efficient.

## 2. User's target environment and constraints

| Item | Target |
|---|---|
| Laptop | HP Pavilion Aero 13-be |
| CPU | AMD Ryzen 7 5800U |
| RAM | 16 GB |
| GPU | Integrated AMD Radeon |
| OS | Windows 11 Pro, version 10.0.26300 |
| Minecraft | Fabric 26.3 |
| Launcher | Portable Prism Launcher |
| Eventual use case | Singleplayer-to-LAN, approximately four players |

A supplied Windows screenshot showed VBS, a hypervisor, Hypervisor-enforced Code Integrity, and Kernel DMA Protection active. This confirms some hypervisor/security features are running; it does not prove a particular VM, container, or isolation setup is ready.

### Isolation requirements

- Do not use the personal PC for the first proof of concept.
- Prefer ephemeral GitHub-hosted workers initially.
- If local testing is later added, isolate it from normal Windows files, applications, and the user's everyday Prism instances.
- Avoid broad cleanup paths, arbitrary pull-request code, and scripts that spread files outside a dedicated test directory.
- For local Ryzen testing, keep AC power, Windows/OEM power mode, and background activity consistent; capture CPU clocks, temperature, utilization, memory pressure, and thermal state where possible.
- few clicks to run test, AI sets the tests, benchmarks, and modpack configuration comparisons and the user gets a simple application or script to run it.
- an AI agent should not have to monitor the test throughout progression

## 3. Questions this project must answer

### GitHub worker continuity

**Will one campaign stay on the same worker?** The current workflow runs all scheduled configurations sequentially in one GitHub Actions job, without matrix fan-out. That keeps the runs in the same assigned runner environment for the duration of that job. A later workflow run may receive a different runner. A single runner environment does not guarantee the same physical bare-metal host or CPU package throughout; GitHub manages/virtualizes its hosted infrastructure. Record the runner image and available hardware metadata. GitHub is suitable for validating automation and within-job comparisons, but not necessarily fully proving performance specifically on the user's Ryzen 7 5800U, but it might provide useful comparison of which mods or configurations are better.

### What should be measured?

- **Server simulation:** MSPT distribution/percentiles, tick headroom, throughput, entity counts and CPU use. TPS alone is insufficient because a server can hold 20 TPS while having very different remaining tick-time headroom.
- **Entity and villager AI:** entity ticking, pathfinding, AI workload and correctness.
- **Blocks/redstone:** scheduled updates, redstone processing, hoppers, inventories and block entities.
- **Chunk work:** generation/loading rate, deterministic seed/coordinates, structure generation and memory.
- **Networking:** packet/connection throughput, latency, bandwidth and server CPU under actual client connections where required.
- **Memory/runtime:** heap use, allocation rate, GC frequency/duration/pauses, retention and long-run drift.
- **Client (later):** FPS, frame-time distribution, 1%/0.1% lows, stutter, CPU/GPU and memory telemetry.
- **Integrated server (later):** simultaneous client and logical-server performance in one process.

### How can results be trusted?

Use identical game/loader/Java versions, worlds, workload definitions and settings; fresh, controlled state per run; warmup; repeated measurements; randomized order; host metadata; raw logs; and explicit validity rules. Preserve raw observations. Report sample counts, medians, MAD, paired differences and uncertainty. Never conclude that a mod is faster from one run.

### How should mods be compared?

Start with baseline versus one candidate at a time in the workload domain it claims to improve. Test combinations only when interactions are plausible or single-mod results justify them. Do not test every possible mod combination. Ensure baseline and candidate differ only in the intended mod/configuration and required dependencies.

### What counts as a valid optimization?

Distinguish lower cost for equivalent work from apparent gains caused by slower updates, reduced accuracy, delayed work, less work, or changed simulation behavior. Measure functional correctness and relevant behavior alongside performance.

## 4. Existing repository implementation

Inspect the code and tests before changing anything; this summary is context, not a substitute for source.

The repository currently includes:

- \`.github/workflows/benchmark-server.yml\`: manually triggered, sequential dedicated-server benchmark job.
- \`.github/workflows/validate.yml\`: validation workflow.
- \`adapters/server.py\`: archive-based dedicated-server runner.
- \`configs/server-matrix.json\` and \`configs/example-matrix.json\`: matrix templates.
- \`docs/benchmark-protocol.md\`: benchmark protocol.
- \`scripts/schedule.py\`: seeded randomized-block scheduler.
- \`scripts/run-schedule.py\`: sequential schedule runner.
- \`scripts/host-info.py\`: host fingerprint.
- \`scripts/analyze.py\`: descriptive and paired analysis.
- \`scripts/validate_matrix.py\`: configuration validation.
- Tests for scheduling, analysis, adapter behavior and matrix validation.

### Implemented, as represented by the current repository

- A seeded schedule randomizes configuration order in blocks; each configuration appears once per block.
- Runs execute sequentially through an adapter in one workflow job.
- The server adapter downloads a server-pack archive, checks SHA-256, extracts a fresh copy per run, starts the server, waits for readiness, sends commands, parses configured metrics, records logs/results and shuts down.
- Archive extraction checks for path traversal and rejects archive links.
- Host fingerprinting records available OS, architecture, CPU, logical CPU, memory, Java/Python and GitHub runner information.
- Analysis reports sample counts, medians, MAD, min/max and candidate-minus-baseline differences paired by block.
- Matrix validation checks structure, unique IDs, baseline references, archive URL/checksum shape, commands and metric regex capture groups.
- The manual workflow validates, generates a schedule, runs it sequentially, analyzes results and uploads artifacts (currently with 90-day retention).

### Current limitations — do not assume these are solved

- \`configs/server-matrix.json\` is a template with placeholder \`example.invalid\` URLs and zero checksums; it is not ready for a real campaign.
- The \`tick-sprint\` scenario is only a smoke test, not a representative entity, villager, redstone, hopper, chunk, memory or networking benchmark.
- Metric regexes must be verified against real output from the exact server/version.
- The adapter expects complete server-pack archives and console commands; it does not yet resolve arbitrary mod dependencies or build every pack from Modrinth/CurseForge.
- Host fingerprinting is not continuous telemetry: temperature, effective clocks, power, thermal throttling and timestamp-aligned telemetry need additional work.
- Spark, Carpet, MineBench, HeadlessMC/MC-Runtime-Test and client benchmarking are candidates, not established integrations.
- A successful startup or smoke test does not establish benchmark validity.

The workflow currently uses Ubuntu 24.04, Python 3.12 and Temurin Java (default input 25). Confirm the Java version against the exact Minecraft/server distribution before a real campaign; the workflow default is configurable, not a universal compatibility guarantee.

## 5. First milestone: GitHub-only server campaign

1. Prepare trusted baseline and candidate dedicated-server archives with the same Minecraft/Fabric/Java versions and equivalent world/workload state.
2. Pin each archive with HTTPS and SHA-256. A checksum verifies file identity, not that the archive is safe; only use trusted sources.
3. Replace placeholder matrix values and verify server root, startup arguments, readiness pattern and metric regexes against actual output.
4. Use one manually triggered workflow job to execute all configurations serially.
5. Run a small initial campaign, inspect the Actions artifact (schedule, seed, raw JSON, logs, host fingerprint and analysis), and confirm the result identity matches the planned schedule.
6. Repeat with additional randomized campaigns if needed.

Keep secrets out of matrices, URLs, logs and artifacts. Use minimal workflow permissions. Do not execute untrusted pull-request code or archives. Store large raw campaign output as Actions artifacts by default; version control test definitions, scripts, schemas and documentation.

## 6. Experimental protocol

### Randomized blocks

One block contains one run of every configuration, in seeded randomized order. For example, baseline plus three candidates and five repetitions means five blocks and 20 runs. This is preferable to running all baseline repetitions first and all candidates later, because it distributes configurations across changes in temperature, boost clocks and background load. Preserve the seed, block, position and timestamps. Randomization reduces order bias; it does not eliminate thermal effects or guarantee physical-host identity.

### Control variables and validity

For each campaign, pin and record:

- Minecraft, Fabric loader, Java and server distribution versions.
- Mod filenames/versions/JAR hashes, dependencies and configuration hashes.
- Server-pack URL and archive SHA-256.
- World snapshot identity/hash, seed and workload setup.
- Scenario commands, warmup, measurement duration, cooldown/settling and stop conditions.
- Host/runner metadata and available time-aligned telemetry.

Use the same warmup and workload for all configurations. Decide explicitly whether process startup and cache state are part of the test. Freshly extract/reset the world for each run where required. For sustained-load tests, thermal steady state may be the target; do not add arbitrary cooldowns that change the question. For transient tests, define a consistent settling rule.

Flag crashes, incomplete setup, missing metrics, failed chunk loading, thermal throttling and significant background activity using predeclared rules. Preserve failed and invalid runs with reasons; do not silently discard inconvenient observations. Avoid concurrent benchmark jobs on the same worker.

### Analysis

For each metric/configuration report valid \(n\), invalid/missing counts and reasons, median, MAD, min/max, and paired candidate-minus-baseline differences within each block. Include percentage changes only where meaningful. Add confidence intervals only when the number and independence of observations justify them. Do not treat many samples from one Minecraft process as independent process repetitions.

Report MSPT distributions/percentiles and throughput, not TPS alone. Keep absolute values as well as percentages. State workload-specific conclusions; a chunk-generation gain does not establish an entity-ticking gain.

## 7. Server benchmark suites, in priority order

| Priority | Suite / workload | Main measurements | Relevant candidates |
|---:|---|---|---|
| 1 | Entity simulation: dense mobs, entity ticking, AI and pathfinding | MSPT, tick percentiles, entity counts, CPU, throughput | Async and entity/tick optimizations, Lithium-related changes |
| 2 | Villager AI: fixed population, POIs, job sites and controlled activity | MSPT, pathfinding cost, behavior correctness | AI/pathfinding optimizations |
| 3 | Blocks/redstone: scheduled updates, circuits, hoppers, inventories, block entities | MSPT, update and item throughput, CPU | Alternate Current, Performance Core, block-entity optimizations |
| 4 | Chunk generation/loading: fixed seed, coordinates, radius and structures | Chunks/sec, generation time, MSPT, CPU, memory | C2ME, Fast Noise, Noisium, structure optimizers, SeamlessChunks |
| 5 | Memory/GC and long duration: fixed heap and sustained workload | Heap, allocation, GC pauses, memory trend, MSPT drift | FerriteCore, ModernFix and runtime changes |
| 6 | Networking: repeatable packet workload and connected clients | Throughput, latency, bandwidth, CPU, tick impact | Krypton, PulseNet |
| 7 | Multiplayer: multiple real clients with defined actions | Server MSPT, network and per-player impact | Network and simulation candidates |

Carpet-generated entities can create repeatable technical workloads, but they are not substitutes for four real player connections. A genuine multiplayer test requires separate client connections. Every scenario needs deterministic setup, workload, warmup, measurement window, output metrics and correctness/validity checks.

## 8. Tooling under consideration

| Tool | Intended role | Important distinction/status |
|---|---|---|
| **MC-Runtime-Test / HeadlessMC** — https://github.com/headlesshq/mc-runtime-test | Headless Minecraft launch, startup checks, world entry and GameTests in CI | Functional automation, not a complete performance benchmark. Previously investigated notes indicated Fabric and Minecraft 26.1–26.3 support and multi-version/modloader workflows; re-check current docs. |
| **Spark** — https://spark.lucko.me/ | CPU profiles, tick diagnostics and memory/runtime investigation | Profiler, not scheduler or workload generator. Verify current Fabric/version support and capture/export interface. |
| **Carpet** — https://github.com/gnembon/fabric-carpet | Technical commands and controlled workloads | Useful for world/workload setup; not a substitute for actual clients. |
| **MineBench** | Potential automated client benchmark with JVM-triggered execution and structured JSON/CSV output | Promising from prior research, but exact project, interface, supported versions and CI suitability remain unverified. |
| **BenchBurner** — https://modrinth.com/mod/benchburner/ | Potential client benchmark/recorder | Prior notes described FPS/frametime, 1%/0.1% lows, hardware/RAM telemetry, CSV and a bundled test world; keybinds and 26.3 support need verification. |
| **Prism Launcher** — https://prismlauncher.org/ | Eventual local client/instance context | Portable version is the user's current launcher. |

Conceptual stack: this repository handles orchestration, scheduling and statistics; MC-Runtime-Test handles launch/functional validation; Carpet/GameTests create workloads; Spark diagnoses server bottlenecks; MineBench or BenchBurner may support later client tests.

## 9. Mod inventory and research candidates

This inventory records the user's supplied current/planned pack and investigated candidates. It is not proof of installation or Fabric 26.3 compatibility. Classify each mod by client/server/both side before putting it in a dedicated-server archive.

### Existing or planned modpack

Animatica Refabricated; Anvian's Lib; AppleSkin; BadOptimizations; Balm; Better Mount HUD; BetterF3; BetterGrassify; BetterResolution; Boat Item View; CC: Tweaked; Cape Provider; Cherished Worlds; Client Tweaks; Cloth Config; Clumps; C2ME; Config Manager; Continuity; Controlling; Crawl; Don't Hide My Items!; Dynamic FPS; Entity Model Features; Entity Texture Features; EntityCulling; Fabric API; Fabric Language Kotlin; Fast Noise; FastQuit; FerriteCore; Freelook; FrozenLib; Fzzy Config; ImmediatelyFast; Inventory HUD+; Ixeris; Jade; LambDynamicLights; Lithium; Living Horizon; Main Menu Credits; Mod Menu; More Chat History; Mount Opacity; Mounts Stay Still; Mouse Tweaks; ModernFix; Not Enough Crashes; OptiGUI; Optimized Cushions; Optimized Block Entities; Particle Core; Placeholder API; Quick Skin; RailOptimization; Reese's Sodium Options; Renice Shot; ScalableLux; Searchables; Shulker Box Tooltip; Simple Movable Block Entities; Simple Silky Touch; Sodium; Sodium Extra; Sodium Extra Information; Sodium Shadowy Path Blocks; Trade Cycling; Villager Inventory Plugin; Voxy; Voxy Extra; Voxy Seam Fix; Voxy Snow, Water & Ice Fix; Voxygen; YetAnotherConfigLib; ZConfig; Zoomify; disable front camera; e4mc.

### Optimization candidates investigated

| Candidate | Research area / question |
|---|---|
| Alternate Current | Redstone update optimization; test throughput and behavior equivalence. |
| Async | Experimental entity/random-tick multithreading; identify exact parallelized work, synchronization and correctness risks. |
| Chunky | Chunk pre-generation; distinguish preparation time from runtime generation. |
| Gluon | General performance optimization; verify actual mechanism and supported platform. |
| Immersive Optimization | Distributed/scheduled workload optimization; verify scope and behavior. |
| Krypton | Networking; measure CPU, latency and throughput. |
| Performance Core | Chunk, hopper and server optimization; determine whether it affects steady-state gameplay or mainly loading. |
| PulseNet | Networking/packet optimization; verify implementation and measure with connected clients. |
| Scalable | Dynamic server workload management; establish what work it changes. |
| ScalableLux | Lighting optimization; already in the supplied modpack list. |
| SeamlessChunks | Chunk delivery/worker scheduling; identify workload and overlap. |
| Sepals | Experimental server optimization; verify exact behavior. |
| ServerCore | Server simulation optimization; determine whether gains come from equivalent work or reduced frequency/fidelity. |
| SiliciumX | Claimed modular CPU, memory and rendering optimization; separate client/server claims and identify mechanisms. |
| Spark | Profiling/diagnostics, not itself a performance optimization. |
| Three Dash Structure Optimizer | Structure-generation optimization; likely lower priority if vanilla structure generation is not a target workload. |
| TickWeave | Entity/block-entity calculation optimization; clarify mechanism before testing. |
| Worldthreader | Parallel dimension ticking; evaluate throughput, synchronization, correctness and stability. |

### Other projects mentioned

- **C2ME OpenCL addon:** experimental chunk-processing acceleration.
- **Noisium Forked:** world-generation noise optimization.
- **Skein:** parallel server ticking; previously noted as Forge/NeoForge-oriented.
- **Structure Layout Optimizer:** structure-generation optimization.
- **Threadcore:** region-based parallel ticking; previously noted as targeting older Minecraft versions.
- **Fabrolia:** user flagged as interesting; identify the exact project, architecture, loader/version and related parallel/region-ticking projects before evaluating.

These descriptions are research leads, not verified specifications. Before a candidate enters a matrix, record its canonical URL, release/version, JAR hash, Minecraft/loader support evidence, runtime side, dependencies/conflicts, changed behavior, configuration and relevant test domain.

### User's initial shortlist and priorities

- **Likely additions to investigate:** Krypton, Worldthreader and PulseNet.
- **High interest:** Alternate Current, Async, SeamlessChunks, SiliciumX and Fabrolia.
- **Needs explanation/verification:** Performance Core, TickWeave, ServerCore and SiliciumX mechanisms.
- **Lower/conditional priority:** Three Dash Structure Optimizer, because the pack mainly uses vanilla structures.
- **Diagnostic tool:** Spark.
- **Specific concern about ServerCore:** determine whether it makes equivalent work cheaper or instead slows processes/uses less accurate methods. Measure behavior as well as MSPT.

## 10. Test scope and architecture

Keep these test classes distinct:

- **Dedicated server (now):** headless, isolates server simulation from client rendering and fits GitHub Actions. It does not measure GPU/rendering or fully reproduce integrated-server behavior.
- **Integrated server (later):** singleplayer logical server shares a process and resources with the client; needs synchronized client/server measurements.
- **Client rendering (later):** standardized world/scene, camera path, render distance, settings, shaders/resource packs and warmup; measure frame times and hardware telemetry.
- **Real multiplayer (later):** independent client connections, not only simulated entities.

Proposed automation architecture:

1. **AI/test controller:** proposes a hypothesis and bounded campaign; checks project state and analyzes results.
2. **Declarative matrix/scenarios:** versions, mod hashes, configs, worlds, commands, metrics and validity rules.
3. **Scheduler:** reproducible randomized blocks.
4. **Launcher/server adapter:** prepares clean instances, starts/stops Minecraft and controls scenarios.
5. **Workload controller:** Carpet, GameTests, scripted clients or deterministic commands.
6. **Profiler/telemetry:** Spark plus JVM/host collectors.
7. **Result collector:** JSON/CSV, logs, profiles, metadata and validity flags.
8. **Analyzer/reporter:** descriptive and paired statistics plus evidence-based interpretation.

AI output must distinguish measured **observations**, evidence-based **interpretations**, untested **hypotheses**, and proposed **recommendations**. Do not fabricate compatibility, metrics, or successful runs. Ask for approval before costly, destructive, security-sensitive or out-of-scope operations.

## 11. Result and repository requirements

Every run should retain run/config/scenario IDs, block/position/seed, timestamps, validity and failure reason, game/loader/Java versions, mod list and hashes, config/world/archive hashes, workload commands, warmup/measurement durations, host metadata, metrics, logs, crash reports and profiler output.

The campaign report should include sample counts, invalid runs/reasons, median/MAD/min/max, paired block differences, absolute and percentage changes, justified confidence intervals, environmental flags, correctness changes, limitations and next experiment.

Raw results are evidence and must remain available; analysis is derived. Keep code, schemas, test definitions and docs in Git. Store large raw campaign artifacts in GitHub Actions artifacts by default. Preserve schedule and seed. Validate configuration before consuming runner time.

## 12. Roadmap

1. **GitHub-only proof of concept:** trusted baseline/candidate server packs; real checksums; confirm Java compatibility; replace template matrix; verify readiness/metric patterns; run a small sequential campaign; inspect artifacts and runner metadata.
2. **Useful server workloads:** entity/villager, redstone/hopper/block entities, deterministic chunk generation, memory/GC, long-duration stability and networking with real clients where required.
3. **Diagnostics and AI:** continuous telemetry, Spark capture/export, strict schemas, agent-authored bounded campaigns, validation, automated analysis and follow-up suggestions.
4. **Isolated Windows runner:** dedicated environment, safe file boundaries and Ryzen-specific telemetry; only after GitHub proof of concept.
5. **Client/integrated/multiplayer:** evaluate MineBench/BenchBurner, automate clients, add frame-time and integrated-server tests, then multi-client LAN workloads.

## 13. Agent operating rules

- Read this file, then inspect the current code, tests, workflow and schemas before acting.
- Treat repository implementation as the authority for what exists; this file records intent and context.
- Separate implemented, planned, candidate and unverified features.
- Re-check third-party docs for exact Minecraft/Fabric/Java versions before integration.
- Prefer single-mod, domain-specific tests before combinations.
- Pin inputs, preserve raw data and make schedules reproducible.
- Do not claim causation from noisy or insufficient samples.
- Keep the initial workflow GitHub-only and server-side.
- Treat archives and startup commands as executable untrusted input; use trusted sources, HTTPS, hashes and minimal permissions.
- Never put secrets in tracked configs or artifacts.
- Run validation/tests after code changes and report what actually passed.

## 14. Key references

- Project: https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons
- MC-Runtime-Test: https://github.com/headlesshq/mc-runtime-test
- Example MC-Runtime-Test workflow: https://github.com/headlesshq/mc-runtime-test/blob/main/.github/workflows/test-local-action.yml
- BenchBurner: https://modrinth.com/mod/benchburner/
- Spark: https://spark.lucko.me/
- Fabric Carpet: https://github.com/gnembon/fabric-carpet
- Prism Launcher: https://prismlauncher.org/

**North star:** a GitHub-only, reproducible dedicated-server campaign that runs baseline and candidate packs sequentially in one job, from controlled clean states, with randomized repetitions, trustworthy metrics, host metadata, raw artifacts and paired analysis. Use that foundation before investing in local Ryzen testing, integrated-server testing or client benchmarks.
