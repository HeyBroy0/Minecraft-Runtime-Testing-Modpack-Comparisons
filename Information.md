# Minecraft Runtime Testing — Project Information

> Canonical project brief for human contributors and AI agents.
>
> Last consolidated: 2026-12-26  
> Repository: https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons  
> Primary objective: build a reproducible, automated Minecraft Fabric performance-testing laboratory, beginning with dedicated-server benchmarks and later expanding to client-side and integrated-server tests.

## 0. Instructions for AI agents working on this repository

Treat this file as the project-level source of intent and constraints. Before proposing or changing code:

1. Inspect the current repository implementation, tests, workflow files, and configuration schemas. Do not assume this document describes code that already exists.
2. Keep **implemented behavior**, **planned behavior**, **candidate integrations**, and **unverified claims** distinct. Never present a proposed feature as implemented.
3. Preserve reproducibility: pin versions and inputs, preserve raw observations, record test order and environment metadata, and make generated schedules reproducible from their seed.
4. Prefer controlled, domain-specific comparisons over testing every possible combination of mods.
5. Run automated validation and tests after changes. Do not fabricate test results, compatibility, benchmark data, or profiler support.
6. Keep the initial benchmark path GitHub-hosted and server-side. Do not require the user's Windows laptop or modify its files for the initial proof of concept.
7. Treat downloaded server-pack archives and their startup commands as executable, untrusted input until verified. Require HTTPS and SHA-256 pinning; do not add secrets to configuration files.
8. Keep server simulation, integrated-server simulation, client rendering, networking, and functional GameTests as separate test classes unless a test explicitly measures an interaction between them.
9. When reporting performance, show sample counts and variability. Do not claim a mod is faster from one run or from noisy, unpaired observations.
10. Ask for human approval before introducing costly, destructive, security-sensitive, or hardware-specific actions.

### Source-of-truth hierarchy

- **Repository code and passing tests** describe what the project currently implements.
- **This file** describes project intent, hardware target, test requirements, candidate tools, mod inventory, and roadmap.
- **External project documentation** determines current third-party compatibility and interfaces. Re-check it for the exact Minecraft, Fabric, Java, and mod versions before integration.
- The version and compatibility notes below are research context, not blanket guarantees.

---

## 1. Project objective

Build a comprehensive and reproducible Minecraft runtime performance-testing environment that can compare optimization mods and configurations under controlled workloads.

The intended system must:

- Compare an unmodded or minimally modded baseline against candidate mod configurations.
- Run multiple benchmark configurations automatically.
- Repeat tests sufficiently to distinguish real changes from normal measurement variation.
- Control or account for run order, CPU boost behavior, thermal changes, power state, background load, cache state, and other environmental effects.
- Store test definitions, execution logic, raw results, analysis, and reports in GitHub.
- Support an AI agent in creating test scenarios, launching campaigns, checking validity, analyzing results, and proposing follow-up experiments.
- Require minimal ongoing supervision after the benchmark environment and safety boundaries are configured.
- Keep initial testing isolated from the user's everyday Windows installation and applications.
- Eventually support dedicated-server, integrated-server, and client-side testing.

### Implementation priority

1. **First:** dedicated-server performance benchmarks on GitHub-hosted runners.
2. **Next:** better server workloads and runtime telemetry; use profiles and metrics to explain performance changes.
3. **Later:** integrated-server / singleplayer-to-LAN tests.
4. **Later:** client-side rendering, frame-time, GPU, and client memory tests.
5. **Eventually:** coordinated real multiplayer tests with multiple independent client connections.

The immediate question is whether a useful first benchmark campaign can run entirely in GitHub Actions before installing or running the harness on the user's personal PC.

## 2. Target hardware and operating environment

The user's eventual local target machine is:

| Component | Target |
|---|---|
| Laptop | HP Pavilion Aero 13-be |
| CPU | AMD Ryzen 7 5800U |
| Memory | 16 GB RAM |
| GPU | Integrated AMD Radeon graphics |
| Operating system | Windows 11 Pro |
| Windows version reported | 10.0.26300 |
| Mod loader | Fabric |
| Minecraft target | 26.3 |
| Launcher | Portable Prism Launcher |

### Virtualization and Windows security context

A previously supplied Windows virtualization screenshot indicated:

- Virtualization-based security (VBS) running.
- A hypervisor detected.
- Hypervisor-enforced Code Integrity running.
- Kernel DMA Protection enabled.

This establishes that Windows hypervisor-related security functionality is active. It does **not** establish that every virtualization feature, virtual machine configuration, nested-virtualization option, or isolation workflow is ready.

Do not infer that the machine is ready for a particular VM/container workflow without checking the relevant Windows features and configuration.

### Local-machine testing constraints

When local testing is eventually introduced:

- Keep the benchmark environment separate from the user's normal game profile and personal files.
- Use a dedicated benchmark directory or VM/container strategy with explicit boundaries.
- Do not point test cleanup scripts at broad user directories.
- Do not run arbitrary repository pull-request code on the personal machine.
- Plug the laptop into AC power and hold Windows power mode and OEM performance settings constant.
- Record battery/AC status, power mode, CPU temperature, effective clock, utilization, and relevant GPU/system-memory telemetry where obtainable.
- Avoid simultaneous benchmark jobs on the same machine.

The user's immediate preference is **not to use the personal PC for the first test**.

---

## 3. Current repository state — verified from the repository tree

The repository already contains a benchmark harness foundation. It is not yet a complete automated Minecraft performance laboratory.

### Files currently present

- \`.github/workflows/benchmark-server.yml\`: manually triggered, sequential dedicated-server benchmark workflow.
- \`.github/workflows/validate.yml\`: lightweight validation workflow.
- \`adapters/server.py\`: archive-based dedicated-server execution adapter.
- \`configs/example-matrix.json\`: example scheduler matrix.
- \`configs/server-matrix.json\`: dedicated-server matrix template.
- \`docs/benchmark-protocol.md\`: protocol and statistical-analysis notes.
- \`scripts/schedule.py\`: deterministic randomized-block schedule generator.
- \`scripts/run-schedule.py\`: sequential adapter runner.
- \`scripts/host-info.py\`: host fingerprint collection.
- \`scripts/analyze.py\`: median, median absolute deviation, and paired-difference analysis.
- \`scripts/validate_matrix.py\`: benchmark matrix validation.
- \`tests/test_schedule.py\`, \`tests/test_analyze.py\`, \`tests/test_server_adapter.py\`, \`tests/test_validate_matrix.py\`: automated tests.

### Implemented capabilities visible in the repository

| Component | Verified behavior |
|---|---|
| Randomized scheduler | Creates reproducible randomized blocks from a seed; each selected configuration appears once per block; attempts to avoid identical configurations across adjacent block boundaries and balances positions. |
| Sequential runner | Executes scheduled runs serially through an external adapter and checks the expected result identity and metrics object. |
| Dedicated-server adapter | Downloads a server-pack archive, validates SHA-256, extracts a fresh working copy for each run, starts the server, waits for a readiness pattern, sends scenario commands, parses configured metric patterns, records logs/results, and stops the server. |
| Archive safety | Checks archive paths against traversal and rejects archive links. |
| Host fingerprint | Records OS, architecture, CPU model where available, logical CPU count, memory where available, Java/Python details, and GitHub runner metadata. |
| Analyzer | Reports per-configuration medians, median absolute deviations, min/max, sample counts, and candidate-minus-baseline differences paired by randomized block. |
| Matrix validator | Checks configuration/scenario structure, unique IDs, baseline reference, server-pack URL/checksum shape, command presence, and metric regex capture groups; rejects template URLs and zero checksums unless explicitly allowed for schema tests. |
| Tests | Includes scheduler and analyzer tests plus a simulated console server integration test and archive path-traversal test. |
| GitHub workflow | Runs validation, schedule generation, sequential execution, analysis, and artifact upload in one manually triggered job. |

### Important implementation limitations

- The current example server matrix contains placeholder \`example.invalid\` archive URLs and all-zero SHA-256 values. It is a template and is **not ready for a real benchmark campaign**.
- The current \`tick-sprint\` scenario is an initial smoke test. It is not a substitute for the target entity, villager, redstone, hopper, chunk-generation, memory, networking, or multiplayer workloads.
- Metric extraction depends on configured regular expressions matching the actual server output. Verify every pattern against the exact Minecraft version, Fabric server distribution, command implementation, and log format.
- The adapter currently expects a complete server-pack archive and console commands; it does not automatically build every modpack from Modrinth/CurseForge or resolve unpinned mod dependencies.
- Spark, Carpet, MineBench, HeadlessMC/MC-Runtime-Test, and a real client benchmark integration are not established as fully integrated merely because they are discussed in this file.
- Host fingerprinting is not yet comprehensive continuous telemetry. In particular, CPU temperature/effective clocks, GPU telemetry, power draw, thermal-throttling state, and timestamp-aligned telemetry may need a dedicated collector.
- A successful smoke test or parsed metric is not automatically evidence of a scientifically valid performance test.

---

## 4. GitHub-hosted testing strategy and worker semantics

### Preferred first experiment

Run the first end-to-end campaign entirely on GitHub-hosted infrastructure:

1. Prepare trusted, checksum-pinned dedicated-server archives for baseline and candidate configurations.
2. Put a clean and reproducible world snapshot inside each archive, or otherwise provide an explicitly controlled world setup.
3. Configure a benchmark matrix with the same Minecraft, Fabric, Java, world, and scenario inputs for all compared configurations.
4. Trigger the repository's manual \`Dedicated server benchmark\` workflow.
5. Let its one job execute every scheduled configuration sequentially.
6. Download the Actions artifact and inspect raw JSON, logs, schedule, host fingerprint, and analysis.
7. Repeat with another seed or campaign when appropriate.

This allows a first experiment without installing the testing harness or changing the user's Windows environment.

### Does a worker switch machines during the campaign?

The current workflow is intentionally designed so that **one GitHub Actions job** runs all scheduled configurations sequentially on one allocated GitHub-hosted runner environment. The workflow does not fan configurations out into separate matrix jobs. This is the correct structure for within-campaign comparisons.

Interpret “same worker” precisely:

- All runs in one job execute sequentially in the same assigned runner environment; the workflow does not request a new runner for every configuration.
- A later workflow run is a new job and may receive a different runner.
- A runner VM/environment being the same does not prove that the same physical bare-metal host, CPU package, or underlying cloud hardware is guaranteed for the entire experiment. GitHub-hosted infrastructure is virtualized/managed infrastructure; physical-host continuity and low-level hardware identity should not be assumed unless documented and measured.
- Therefore, GitHub-hosted runs can validate the automation and compare configurations within one job, but they are not a substitute for eventual same-physical-laptop testing when the claim concerns the Ryzen 7 5800U specifically.
- Record available runner image, CPU model, logical CPU count, memory, OS image, and workflow metadata. Compare campaigns only when the hardware/runner class is sufficiently consistent.
- Do not run competing benchmark jobs concurrently on the same worker. Repository Actions concurrency prevents overlapping campaigns for the same workflow/ref group, but other workflows or workloads may still exist; treat host exclusivity as an experimental requirement and verify it where possible.

### Current workflow behavior

The checked-in workflow currently:

- Uses \`ubuntu-24.04\`.
- Sets up Temurin Java, defaulting to Java 25 via workflow input.
- Sets up Python 3.12.
- Validates the selected matrix, compiles Python files, and runs unit tests.
- Generates a seeded randomized schedule.
- Runs the schedule sequentially through \`python adapters/server.py\`.
- Analyzes available raw result JSON after execution.
- Uploads results, schedule, logs, host information, and analysis as an Actions artifact with 90-day retention.
- Uses a single job and explicitly avoids matrix fan-out for benchmark configurations.

The Java version must be checked against the exact Minecraft target and server-pack requirements before a real campaign. The workflow's default is a configurable input, not a universal requirement.

### Isolation and trust model

GitHub-hosted runners are useful because they are ephemeral CI environments rather than the user's everyday Windows installation. However:

- The server-pack startup command is executed by the workflow. Only use archives you trust.
- SHA-256 detects content mismatch; it does not prove that the archive is benign.
- Keep secrets out of public matrix files, URLs, logs, and artifacts.
- Use minimal workflow permissions.
- Do not execute untrusted pull-request code or archives as part of a benchmark job.
- Keep benchmark artifacts free of private worlds, access tokens, and unrelated personal information.

---

## 5. Experimental design and measurement validity

### Randomized-block schedule

The core comparison design is a randomized-block experiment:

- One block contains one run of every selected configuration.
- Configuration order is randomized within each block using a stored seed.
- The scheduler attempts to avoid the same configuration appearing at the end of one block and the beginning of the next.
- A fixed matrix, repetition count, and seed generate a reproducible schedule.
- Use a different seed for a later independent campaign when a new randomized order is desired.

Example: with baseline plus three candidates and five repetitions, schedule five blocks, each containing all four configurations once, for 20 total runs.

This is preferable to running five baseline repetitions followed by five candidate repetitions, because configuration runs are distributed across the campaign rather than being confounded with one portion of the host's temperature/clock/background-load trajectory.

### Run protocol requirements

For every campaign:

1. Pin Minecraft version, loader version, Java version, server distribution, mod JARs, mod configuration, world snapshot, benchmark scenario, and benchmark scripts.
2. Record exact mod filenames, versions, hashes, configuration hashes, world identifier/hash, and archive hash.
3. Define setup, warmup, measurement, cooldown, and cleanup behavior explicitly.
4. Execute benchmark configurations serially on the same runner/job. Do not run competing jobs concurrently.
5. Use randomized blocks and preserve schedule, seed, block number, position, and timestamps.
6. Collect host telemetry during runs when possible, with timestamps that can be aligned to run intervals.
7. Flag crashes, incomplete world preparation, missing metrics, failed chunk loading, thermal throttling, significant background activity, and other validity problems.
8. Preserve every raw observation and log. Do not silently delete inconvenient runs.
9. Report per-run values, sample counts, medians, spread, and paired/block-level differences.
10. Add confidence intervals or stronger inference only when the number and independence of observations justify them.
11. Repeat the campaign if environment or test conditions changed materially.

### Warmup, cooldown, thermal state, and clocks

- Do not benchmark immediately after startup unless startup cost is the target measurement.
- Use a scenario-specific warmup that is identical across configurations.
- Keep world/cache state controlled and explicitly decide whether fresh process startup is part of the benchmark.
- Interleaving reduces time-order confounding; it does not eliminate thermal effects.
- A blanket cooldown between every test is not always correct. For sustained-load workloads, thermal steady state may be the actual target; measure it deliberately.
- For transient benchmarks, define and record a cooldown/settling rule.
- Record CPU effective clocks, utilization, temperature, package power where accessible, and thermal-throttling indicators.
- Also record RAM pressure, GPU telemetry where relevant, AC/battery state, OS power mode, and background process load.
- Reject or flag invalid conditions according to predeclared rules, not after inspecting which configuration benefited.

### Statistical analysis

For each configuration and metric, report:

- Number of valid observations (\`n\`).
- Median.
- Median absolute deviation (MAD).
- Minimum and maximum.
- Invalid/missing run count and reasons.
- Paired candidate-minus-baseline differences for matching blocks.
- Median paired difference and its spread.
- Percentage difference where meaningful and denominator is nonzero.
- Confidence intervals when adequate independent blocks exist.

The natural comparison unit is the randomized block: compare candidate and baseline from the same block, then summarize block-level differences.

Do not treat many samples taken inside one Minecraft process as independent process-level repetitions. For startup-sensitive or client benchmarks, decide whether each run requires a fresh process. For steady-state tests, define whether the same process is intentionally retained and why.

### Result interpretation principles

- TPS alone is insufficient. A server can maintain 20 TPS while having very different remaining tick-time headroom.
- Prioritize MSPT distributions/percentiles and workload throughput, not just a single average.
- Report both absolute values and relative changes.
- A mod's optimization may apply only to one workload domain. Do not generalize a chunk-generation result to entity simulation or networking.
- Separate performance effects from behavioral tradeoffs such as reduced update frequency, lower accuracy, delayed work, or changed simulation semantics.
- A mod that lowers load by reducing work or changing fidelity is not necessarily making the original workload execute more efficiently; describe exactly what changed.

---

## 6. Benchmark suites to build

Build server-side suites first, in the following priority order. Each scenario should define a reproducible world/workload, exact setup commands, warmup, measurement interval, stop condition, output metrics, and validity rules.

| Priority | Suite | Workload | Primary measurements | Candidate areas |
|---:|---|---|---|---|
| 1 | Entity simulation | Dense entities, mob AI, pathfinding, entity ticking | MSPT distribution, tick duration, entity count, CPU utilization, throughput | Async, entity-processing optimizations, Lithium-related changes, experimental parallel ticking |
| 2 | Villager AI | Fixed villager count and profession/job-site/POI configuration with controlled pathfinding and activity | MSPT, per-tick CPU cost where available, pathfinding workload, behavior correctness | Entity AI and pathfinding optimizations |
| 3 | Block and redstone processing | Redstone updates, scheduled block ticks, hoppers, inventories, block entities | MSPT, update throughput, hopper transfer throughput, CPU cost | Alternate Current, Performance Core, block-entity optimizations |
| 4 | Chunk generation and loading | New-chunk generation, fixed seed/coordinates, structure generation, chunk loading | Chunks/second, generation time, MSPT, CPU utilization, memory | C2ME, Fast Noise, Noisium, structure-generation optimizers, SeamlessChunks |
| 5 | Memory and garbage collection | Sustained fixed workload with known heap settings | Heap use, allocation rate, GC frequency/duration, pause percentiles, retained memory | FerriteCore, ModernFix, memory/runtime-related changes |
| 6 | Networking | Repeatable packet/connection workload with actual connected clients where required | Packet throughput, CPU cost, latency, bandwidth, tick impact | Krypton, PulseNet |
| 7 | Long-duration stability | Sustained representative workload | Memory trend, GC behavior, MSPT drift, crash/hang count, resource trend | All relevant combinations |
| 8 | Multiplayer workload | Several real client connections interacting with the same server | Server MSPT, network metrics, connection behavior, per-player impact | Networking and server simulation candidates |

### Workload validity

- Carpet-generated entities can help create reproducible entity/block workloads, but they are not substitutes for four actual connected players.
- A genuine multiplayer/LAN test needs separate client connections and a defined client action pattern.
- Chunk generation must use deterministic seeds, coordinates, radius, pre-generation rules, and world snapshots; do not compare different terrain.
- Entity/villager tests must define exact counts, types, AI states, and environment.
- Redstone/hopper tests must define circuit/contraption state, update activity, item throughput, and starting inventories.
- Memory tests need fixed Java heap settings and an explicit duration; startup memory is distinct from long-term retention.
- A tick sprint in an empty or nearly empty world is a smoke test, not a representative server workload.

---

## 7. Proposed automation architecture

The long-term system should be a small Python-based orchestrator around specialized tools and adapters, rather than relying on one mod to do everything.

### Logical components

| Component | Responsibility |
|---|---|
| AI / test controller | Reads project state, proposes test hypotheses, selects configurations/scenarios, asks approval when needed, creates campaign definitions, and analyzes results. |
| Matrix and scenario definitions | Declarative source of truth for mods, versions, hashes, workloads, command sequences, thresholds, and expected metrics. |
| Scheduler | Builds deterministic randomized-block run plans. |
| Minecraft launcher / server adapter | Prepares isolated instances, starts the intended server/client, controls workloads, detects readiness, and performs shutdown. |
| Workload controller | Carpet, GameTests, scripted clients, or controlled in-game command sequences create repeatable scenarios. |
| Profiler and telemetry adapters | Spark and host/JVM telemetry capture runtime behavior and bottlenecks. |
| Result collector | Saves JSON/CSV, logs, profiler captures, metadata, validity flags, and environment fingerprints. |
| Analyzer | Calculates descriptive and paired statistics, identifies regressions, and produces machine-readable summaries. |
| AI performance analyst | Explains observations, distinguishes evidence from hypotheses, suggests targeted follow-up experiments, and drafts reports. |
| GitHub Actions | Runs validated campaigns and stores artifacts for review. |

### AI agent operating loop

1. Read this file and the repository's current implementation.
2. Read the active configuration matrix and scenario definitions.
3. Check third-party version compatibility and pin all resolved dependencies.
4. Propose a bounded set of comparisons with a clear hypothesis.
5. Validate archives, hashes, workload definitions, and expected metrics.
6. Generate a reproducible schedule.
7. Request approval when a change is security-sensitive, expensive, or outside the configured safe scope.
8. Execute the campaign on one worker/job, sequentially.
9. Verify that every result corresponds to its scheduled run.
10. Mark missing, failed, and invalid runs explicitly.
11. Analyze medians, variability, and paired/block-level differences.
12. Produce an AI-readable report with evidence, limitations, and follow-up experiments.
13. Commit only appropriate test definitions/code/reports. Store large raw run artifacts as GitHub Actions artifacts rather than committing them by default.

---

## 8. Minecraft runtime and benchmark tools under consideration

These tools have different roles. Do not assume one replaces the others.

### A. MC-Runtime-Test / HeadlessMC

Repository: https://github.com/headlesshq/mc-runtime-test  
Example workflow: https://github.com/headlesshq/mc-runtime-test/blob/main/.github/workflows/test-local-action.yml

Purpose discussed: run Minecraft in a headless CI environment, including Fabric/Forge/NeoForge workflows, startup, world creation/loading, GameTests, and functional checks.

Previously investigated notes stated support around Minecraft 26.1–26.3 and the ability to launch a modded Fabric instance without a normal desktop session. The original research also noted that the parent project includes GitHub Actions workflows for testing multiple Minecraft versions and modloaders using workflow matrices. Re-verify current supported versions, APIs, and workflow requirements before using this as a dependency.

Potential role in this project:

- Functional validation and smoke tests.
- Confirm a server/client instance launches and reaches a known state.
- Run registered GameTests.
- Test mod compatibility and startup regressions.
- Possibly provide an alternate route to controlled in-game workloads.

It should not be confused with a complete performance benchmark or profiler. Passing a GameTest establishes functional behavior, not performance superiority.

### B. MineBench

Previously identified as a promising automated client benchmark candidate because its interface was described as supporting JVM-argument-triggered execution and structured output (JSON/CSV).

Potential role:

- Automated client-side benchmark execution.
- Repeatable rendering/client workload measurements.
- Hardware metadata and structured benchmark output.

Current integration status: **not verified in this repository**. Before implementation, confirm the exact project/repository, supported Minecraft/Fabric version, automation interface, output schema, world/test methodology, and whether it can run in the intended GitHub environment. Client-side testing is a later phase.

### C. Spark

Purpose: Minecraft runtime profiler and diagnostic tool.

Potential role:

- CPU profiles and hotspot attribution.
- Server tick/MSPT diagnostics.
- Memory and runtime investigation.
- Capturing evidence to explain why a benchmark changed.

Spark is a diagnostic/profiling layer, not by itself a complete randomized benchmark controller. Confirm its current Fabric/Minecraft version support and automate capture/export using its documented interface.

### D. Carpet

Purpose: technical server/gameplay automation and controlled workload construction.

Potential role:

- Reproducible entity, block, redstone, hopper, and other technical workloads.
- Command-driven world setup where the feature set supports it.
- Test harness support for scenarios.

Carpet-generated entities and simulated workloads are not the same thing as actual independent player clients. Use real clients for tests whose outcome depends on client connections, packet flow, or multiplayer behavior.

### E. BenchBurner

Previously investigated page: https://modrinth.com/mod/benchburner/

Earlier notes described BenchBurner as a lightweight Fabric benchmark/recorder option with an overlay and benchmark recording, including FPS/frametime graphs, 1% and 0.1% lows, CPU/GPU telemetry where available, RAM usage, and CSV export. The notes also described a bundled standardized benchmark world and keyboard controls.

The original notes also described the `B` key as opening the bundled benchmark world and the `R` key as starting/stopping manual recording; verify current keybinds before relying on them. Treat those feature details and Minecraft 26.3 compatibility as **claims to re-check against the current release documentation**. Its likely role is client-side measurement, not dedicated-server benchmark orchestration.

### F. MC-Runtime-Test versus MineBench versus Spark versus Carpet

| Tool | Primary job | Does not replace |
|---|---|---|
| MC-Runtime-Test / HeadlessMC | Headless launch and functional/GameTest automation | Performance statistics and rigorous benchmark design |
| MineBench | Potential automated client benchmark and structured output | Server workload generation or full profiler diagnostics |
| Spark | Runtime profiling and bottleneck diagnostics | Randomized scheduling and campaign orchestration |
| Carpet | Workload/world control and technical test setup | Real multiplayer clients or full runtime analysis |
| BenchBurner | Potential client benchmark recording and visualization | Dedicated-server workload orchestration |

Preferred conceptual stack once verified:

- **Automation / functional validation:** MC-Runtime-Test / HeadlessMC.
- **Server performance profiling:** Spark.
- **Repeatable technical workloads:** Carpet and/or purpose-built GameTests.
- **Client performance benchmarking:** MineBench or BenchBurner after version/interface verification.
- **Campaign orchestration and statistics:** this repository's Python scheduler, adapters, and analyzer.

---

## 9. Mod inventory

The following inventory was supplied as the user's current or planned modpack list and research candidates. It is a planning record, **not** proof that every listed mod is installed, available, compatible, or useful on Fabric 26.3.

### A. Existing / planned modpack list

| Mod | Mod | Mod |
|---|---|---|
| Animatica Refabricated | Anvian's Lib | AppleSkin |
| BadOptimizations | Balm | Better Mount HUD |
| BetterF3 | BetterGrassify | BetterResolution |
| Boat Item View | CC: Tweaked | Cape Provider |
| Cherished Worlds | Client Tweaks | Cloth Config |
| Clumps | C2ME | Config Manager |
| Continuity | Controlling | Crawl |
| Don't Hide My Items! | Dynamic FPS | Entity Model Features |
| Entity Texture Features | EntityCulling | Fabric API |
| Fabric Language Kotlin | Fast Noise | FastQuit |
| FerriteCore | Freelook | FrozenLib |
| Fzzy Config | ImmediatelyFast | Inventory HUD+ |
| Ixeris | Jade | LambDynamicLights |
| Lithium | Living Horizon | Main Menu Credits |
| Mod Menu | More Chat History | Mount Opacity |
| Mounts Stay Still | Mouse Tweaks | ModernFix |
| Not Enough Crashes | OptiGUI | Optimized Cushions |
| Optimized Block Entities | Particle Core | Placeholder API |
| Quick Skin | RailOptimization | Reese's Sodium Options |
| Renice Shot | ScalableLux | Searchables |
| Shulker Box Tooltip | Simple Movable Block Entities | Simple Silky Touch |
| Sodium | Sodium Extra | Sodium Extra Information |
| Sodium Shadowy Path Blocks | Trade Cycling | Villager Inventory Plugin |
| Voxy | Voxy Extra | Voxy Seam Fix |
| Voxy Snow, Water & Ice Fix | Voxygen | YetAnotherConfigLib |
| ZConfig | Zoomify | disable front camera |
| e4mc |  |  |

This list mixes likely client-only mods, libraries, server-relevant mods, world-generation/rendering tools, and utility/gameplay mods. Classify by actual runtime side and subsystem before adding a mod to a dedicated-server archive.

### B. Additional optimization mods investigated

| Mod | Research purpose / claimed focus |
|---|---|
| Alternate Current | Redstone optimization |
| Async | Experimental entity multithreading |
| Chunky | Chunk pre-generation |
| Gluon | General performance optimization |
| Immersive Optimization | Distributed/scheduled workload optimization |
| Krypton | Networking optimization |
| Performance Core | Chunk, hopper, and server optimization |
| PulseNet | Networking and packet optimization |
| Scalable | Dynamic server workload management |
| ScalableLux | Lighting optimization; already listed in the modpack |
| SeamlessChunks | Chunk delivery and worker scheduling |
| Sepals | Experimental server optimization |
| ServerCore | Server simulation optimization |
| SiliciumX | Modular CPU, memory, and rendering optimization |
| Spark | Server performance profiling |
| Three Dash Structure Optimizer | Structure-generation optimization |
| TickWeave | Entity and block-entity calculation optimization |
| Worldthreader | Parallel dimension ticking |

The descriptions above reflect the research shortlist, not verified feature specifications. Verify each project's actual implementation, platform, supported versions, maintenance state, configuration, known conflicts, and safety of concurrent execution before testing.

### C. Other projects mentioned

| Mod/project | Purpose / distinction noted |
|---|---|
| C2ME OpenCL addon | Experimental chunk-processing acceleration |
| Entity Culling | Entity visibility optimization; already in modpack list |
| Fast Noise | World-generation noise optimization; already in modpack list |
| Noisium Forked | World-generation optimization |
| Skein | Parallel server ticking; noted as Forge/NeoForge-oriented |
| Structure Layout Optimizer | Structure-generation optimization |
| Threadcore | Region-based parallel ticking; noted as targeting older Minecraft versions |

Again, these are investigation leads. Do not infer current Fabric 26.3 compatibility from this inventory.

---

## 10. Initial candidate shortlist and questions to answer

The original shortlist was selected with the eventual workload in mind: a four-player integrated server used through singleplayer-to-LAN on a Ryzen 7 5800U / 16 GB laptop. The first campaign, however, should use dedicated-server workloads.

### Server reliability and efficiency

| Candidate | User's initial position / question | Benchmark question |
|---|---|---|
| ServerCore | Interested, but concerned its features may improve apparent performance by slowing processes or using less accurate/faster methods rather than making equivalent work more efficient. | Does it reduce CPU cost for equivalent behavior, or does it trade update frequency, accuracy, or responsiveness? Record behavior and fidelity as well as MSPT. |
| Krypton | Most likely addition. | Does networking/packet optimization reduce server CPU cost or latency under a defined network workload? |
| Alternate Current | Interested; needs more information. | Does it improve redstone update throughput and tick cost while preserving circuit behavior? |
| Performance Core | Question: actual game performance or only loading improvements? | Separate steady-state simulation, chunk loading, and startup/generation outcomes. |

### Multithreading experiments

| Candidate | User's initial position / question | Benchmark question |
|---|---|---|
| Worldthreader | Most likely multithreading candidate. | Does parallel dimension ticking improve throughput on the target CPU while preserving correctness and stability? |
| Async | Very experimental but tempting; described in prior notes as experimental entity/random-tick processing multithreading. | What exact tasks are parallelized? Are there race conditions, behavior changes, synchronization overheads, or version limitations? |
| SeamlessChunks | Interesting. | Does it improve chunk delivery/loading or scheduling, and under what workload? |
| TickWeave | Lower initial interest; purpose not understood. | Establish what tick/entity/block-entity work it changes before deciding whether to benchmark it. |
| Fabrolia | Very interesting; user asked for explanation and similar projects. | Identify the exact project, architecture, target loader/version, and related region/parallel-ticking projects before adding it to the test matrix. |

### Additional optimization

| Candidate | User's initial position / question | Benchmark question |
|---|---|---|
| SiliciumX | Interesting description; asked how it works. | Verify which CPU, memory, rendering, or other subsystems it changes; separate client and server claims. |
| Three Dash Structure Optimizer | Uncertain value because the modpack uses mostly vanilla-generated structures. | Test only if structure generation is a meaningful workload or if the mod changes relevant vanilla structure-generation cost. |
| PulseNet | Likely addition. | Determine packet/network changes and measure CPU, throughput, and latency with controlled connected clients. |
| Spark | Profiler candidate. | Use it to diagnose bottlenecks and capture profiles; do not treat its presence as a workload optimization. |

### Candidate evaluation policy

Before a candidate enters a campaign, document:

- Canonical project/repository URL.
- Current release and exact JAR hash.
- Loader and Minecraft compatibility evidence for the selected target version.
- Client/server/both runtime side.
- Exact subsystem and behavior changed.
- Dependencies and conflicts.
- Configuration changes required.
- Known experimental status and data-integrity risks.
- Which benchmark domains can reveal a benefit or regression.
- Whether the comparison should be baseline vs single-mod, or a justified interaction test.

Do not assume that a candidate listed as “likely addition” is approved for production use.

---

## 11. Comparison strategy and test matrix design

Avoid testing the full Cartesian product or power set of every mod. That grows exponentially and produces many low-value comparisons.

Recommended sequence:

1. Establish a stable baseline.
2. Add one candidate mod at a time within its relevant domain.
3. Compare mods with overlapping functions or plausible interactions.
4. Test combined real-world profiles only after single-mod effects are understood.
5. Keep a fixed baseline in every relevant randomized block.
6. Explicitly mark interaction combinations so they are included only when requested/justified.

Suggested test-domain tags:

- \`server-tick\`
- \`entity-simulation\`
- \`villager-ai\`
- \`block-entities\`
- \`redstone\`
- \`chunk-generation\`
- \`chunk-loading\`
- \`lighting\`
- \`networking\`
- \`memory-gc\`
- \`client-rendering\`
- \`integrated-server\`
- \`functional-correctness\`

Do not include a client-only rendering mod in a dedicated-server performance comparison unless there is a justified server-side effect. Keep dependencies required for the tested mod in the configuration, and ensure candidate/baseline differ only in the intended change.

---

## 12. Dedicated server versus integrated server versus client

These are different test targets and must not be conflated.

### Dedicated server — immediate priority

Advantages:

- Separates server simulation from client rendering.
- Easier to automate with server console commands and logs.
- Easier to run as a headless GitHub Actions job.
- Supports controlled server-only mod comparisons.

Limitations:

- Does not measure client rendering or GPU effects.
- Is not identical to the integrated server embedded in singleplayer.
- Does not automatically represent a LAN session with actual players.

### Integrated server — later phase

The eventual user scenario is primarily singleplayer-to-LAN with up to four players. Integrated-server performance can differ because the client and logical server share a process and compete for CPU, memory, and other resources.

This phase needs client launch/automation and synchronized measurement of both client and logical-server activity.

### Client-side — later phase

Client benchmark suite should separately measure:

- Average FPS and frame-time distribution.
- 1% and 0.1% lows where reliably defined.
- Frame-time percentiles and stutter events.
- CPU and GPU utilization/clocks/temperature where accessible.
- RAM/VRAM or shared-memory pressure as applicable.
- Chunk rendering/loading and Voxy overhead.
- Startup and world-entry time if those are explicit scenarios.

Use standardized scenes/worlds, camera paths, render distance, video settings, shader/resource-pack state, and warmup. A benchmark that changes rendering settings between configurations is not a valid direct comparison.

---

## 13. Desired report format

Every campaign should produce both raw machine-readable records and a concise AI-readable report.

### Raw data

Retain:

- Run ID, configuration ID, scenario ID.
- Block, position in block, repetition, seed.
- Start/end timestamps and elapsed duration.
- Validity flag and failure reason.
- Minecraft, loader, Java, server distribution versions.
- Full mod list, versions, JAR hashes, configs and config hashes.
- World/snapshot identity and hash.
- Server-pack URL (without secrets) and SHA-256.
- Workload setup and benchmark commands.
- Warmup and measurement durations.
- Host fingerprint and time-aligned host telemetry where available.
- Metrics, profiler files, server logs, crash reports, and relevant diagnostic output.

### Summary report

For each scenario and metric, report:

- Baseline and candidate identification.
- Valid/invalid/missing sample counts.
- Per-configuration median and MAD.
- Absolute and percentage change.
- Paired block-level differences.
- Confidence intervals where justified.
- Any thermal/background-load/environment flags.
- Functional correctness or behavior changes.
- Evidence-supported interpretation.
- Limitations and possible confounders.
- Recommended next experiment.

The AI analyst must distinguish:
- **Observation:** directly measured result.
- **Interpretation:** explanation consistent with evidence.
- **Hypothesis:** plausible explanation needing another test.
- **Recommendation:** proposed next action, not a measured fact.

Raw results are immutable evidence. Analysis and human-readable reports are derived outputs and must not replace the raw observations.

---

## 14. Repository workflow and data retention

### Repository principles

- Keep test definitions, adapter code, schemas, documentation, and analysis code in version control.
- Keep large raw run output as GitHub Actions artifacts by default, not committed to Git.
- Retain the schedule and seed so run order can be reconstructed.
- Store enough metadata to reproduce the campaign.
- Use checksums for all server-pack archives and other important binary inputs.
- Validate configuration before allocating benchmark time.
- Keep runner permissions minimal.
- Keep benchmark runs sequential and isolated.

### Current server workflow inputs

The manually dispatched workflow currently accepts:

- Matrix path (default: \`configs/server-matrix.json\`).
- Scenario ID.
- Repetition count (default: 5 randomized blocks).
- Randomization seed (default: 20261226).
- Java version (default: 25).

The matrix template currently targets Minecraft \`26.3\`, Fabric, and Java \`25\`, but these values must be confirmed against actual selected releases and the server archives.

### Archive requirements

Each matrix configuration currently describes:

- HTTPS archive URL.
- SHA-256 checksum.
- Server root inside the extracted archive.
- Startup argument array.
- Server readiness regex.
- Startup timeout.

Each scenario currently describes:

- Scenario ID and domain.
- Setup commands.
- Setup wait period.
- Benchmark command.
- Measurement timeout.
- Metric regex patterns with capture groups (prefer named group \`value\`).

Each repetition extracts a fresh copy of the archive so world mutations from a prior repetition do not carry into the next run. Keep the embedded world snapshot identical between candidate and baseline when the scenario requires a fixed world.

### Initial matrix status

\`configs/server-matrix.json\` is currently an example/template, including placeholder archive URLs and checksums. Replace them with valid, trusted, checksum-pinned archives before running a real campaign. The \`tick-sprint\` scenario is only an initial smoke test and should not be used to conclude that an optimization mod improves representative server gameplay.

---

## 15. Development roadmap

### Phase 1 — GitHub-only proof of concept (current priority)

- [ ] Keep the first benchmark campaign off the personal Windows laptop.
- [ ] Build trusted baseline and candidate dedicated-server archives.
- [ ] Pin archive SHA-256 hashes.
- [ ] Validate exact Minecraft/Fabric/Java compatibility.
- [ ] Replace the placeholder server matrix values.
- [ ] Verify the readiness and metric regexes against real server output.
- [ ] Run the existing workflow with a small repetition count.
- [ ] Confirm sequential execution, archive isolation, logs, JSON results, host fingerprint, analysis, and artifact upload.
- [ ] Inspect the artifact and confirm that a single campaign used one runner job/environment.
- [ ] Document actual GitHub runner hardware variability and limitations.

### Phase 2 — Useful server benchmarks

- [ ] Implement repeatable entity and villager workloads.
- [ ] Implement block-entity/hopper and redstone workloads.
- [ ] Implement chunk-generation workloads with deterministic seeds and coordinates.
- [ ] Add memory/GC and long-duration stability scenarios.
- [ ] Add networking tests with actual client connections where required.
- [ ] Establish clear validity criteria and workload correctness checks.
- [ ] Add continuous telemetry collection and timestamp alignment.
- [ ] Integrate Spark profiling and automated capture/export after verifying its current interface.
- [ ] Evaluate Carpet and GameTests for controlled workload setup.

### Phase 3 — AI-assisted campaign authoring and analysis

- [ ] Define strict machine-readable schemas for configurations, scenarios, metrics, and reports.
- [ ] Allow an agent to propose bounded test matrices from a hypothesis and domain.
- [ ] Require matrix/archive validation before execution.
- [ ] Generate explainable schedules and preserve seeds.
- [ ] Produce machine-readable analysis plus a readable report.
- [ ] Have the agent detect missing/invalid runs and ask for approval before reruns that incur cost.
- [ ] Generate follow-up experiments based on uncertainty and observed bottlenecks.

### Phase 4 — Windows local-runner option

- [ ] Design an isolated local execution environment that does not touch normal user files.
- [ ] Port server adapter and telemetry to Windows.
- [ ] Capture Ryzen 7 5800U-specific CPU/thermal/power telemetry.
- [ ] Compare same-machine results under controlled AC/power settings.
- [ ] Avoid running arbitrary pull-request code on the personal laptop.

### Phase 5 — Integrated-server and client testing

- [ ] Add automated client launch and input/workload control.
- [ ] Evaluate MineBench and BenchBurner interfaces and current version support.
- [ ] Add rendering/frame-time suites and client telemetry.
- [ ] Add integrated-server tests.
- [ ] Add four-client LAN/multiplayer tests using separate client connections.
- [ ] Analyze client and server results independently and jointly where relevant.

---

## 16. Key external references

| Resource | URL | Intended relevance |
|---|---|---|
| This benchmark repository | https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons | Source code, workflows, scenarios, documentation, results workflow |
| HeadlessMC / MC-Runtime-Test | https://github.com/headlesshq/mc-runtime-test | Headless Minecraft launch and functional test automation |
| MC-Runtime-Test example workflow | https://github.com/headlesshq/mc-runtime-test/blob/main/.github/workflows/test-local-action.yml | Example CI workflow |
| BenchBurner | https://modrinth.com/mod/benchburner/ | Potential client-side benchmark/recording tool |
| Spark | https://spark.lucko.me/ | Minecraft profiling / diagnostics project |
| Carpet | https://github.com/gnembon/fabric-carpet | Technical server automation and workload control; verify current docs/version |
| Prism Launcher | https://prismlauncher.org/ | Eventual local launcher context |

Third-party tool capabilities and compatibility can change. Confirm from the project's current release page, documentation, source, or changelog before pinning it.

---

## 17. Legacy visual links from the original project notes

The initial consolidated notes contained these embedded visual references. They are retained here as historical context, not as authoritative technical sources or evidence of mod compatibility:

- Minecraft icon image: https://images.openai.com/static-rsc-4/uq3hDC6zKpOY6uW0qhBNlWA0inVG0cfy5i5bRNbBMwCa70DHvOoS6NOSPb1EMHKIIYJfDAeZifnpuLMilbP2HXmZO72-AinuiQLF1aVjXwA7j91EEHySsCKyN2yANtLqLpH2HJy5r8e-W2vB9QQ9JINOtsKeNeFTZlK54214V_U?purpose=inline
- “Socialist Enviro-Sensitive Minecrafting | Shuffle Collective” image: https://images.openai.com/static-rsc-4/Vfl9wqVxN1srSQrxbdkB-HMHm8g1mYnwAxVey5IARCHYPwX3fgp8zmOqjoqrqTKX8e4KGmaPn7E6dA0S5j1B3RroyNV-wKC0Wnk3t-5IgfDQD-4oAnF7G7iciKr4B3L3HLGHJk8vDH6pD1nH0zMaOa5enAbLx8npzYSr6j04OTuY?purpose=inline
- “Sergent_Patate — MineMev” image: https://images.openai.com/static-rsc-4/LKPWpqiBD3id2H50V5AWjzbLPxcwHdPPuUbfu-nqMffBzXW4dkor95_HPnPHeQXR-qW5Dy9zhOwxfYYNQpf8VEnnU1g7eREgCDebb9mbvwE7hn21yg9yX0V20HtjDcfvIZYwRjJEqXA3kYpFgLInwZ58vi4Nq3WXZRdEfRtfIA0?purpose=inline
- Minecraft 1.18 Experimental Snapshot 5 image/article reference: https://images.openai.com/static-rsc-4/ItNg-iGo7zLxzoolIJoWZcPvVpczEPxMRsCIMvl3DyMRQYwYGZqDr_oeHBJKE1bHb8FYrBZbHqXuPIsuGjgYvzmV84wJlvdi-C6VmJ0vU6-C8XPPFDd2PrQafZWoMmIpwMCG7hsqxE98rrINS97ZWQy79VlH3Flp8TEu00zVe9k?purpose=inline
- “Vendetta Gaming Community - Minecraft Server IP” image: https://images.openai.com/static-rsc-4/ilXdhELXjNDbYEZ6F941mByuBxRLkE3c2Zrtq_Pw8vX8FBInNxRNotP1GRqUN2Bww1kAoiT35U_o0ZaYMnlqWtccr4DLG4SXo1iuhO-iZqLADcCx3ovsDUIzCZiJQBwwEY0VB-hg-fBH4R78hF7fBMPZZEDpMmsz_O141bZ8wlA?purpose=inline
- French server RAM guide image: https://images.openai.com/static-rsc-4/mfuYq80vMvchaDE_DadPtaMQljsOP2P1uqQfXe6UQhnSf4CePw2LzRye2ErprHD33LbUlwlCOPgaNkHLLsHpwWmAB3r0ArPVqgQTH1hj_15wgeewOsHqRwJQtY?purpose=inline

These visual URLs were copied from the source notes and may be ephemeral. Do not depend on them for project operation.

---

## 18. Summary / north star

The project is not merely a mod comparison spreadsheet or an FPS overlay. It is intended to become an automated experimental system for Minecraft runtime behavior.

The highest-value first deliverable is a trustworthy GitHub-only dedicated-server campaign that:

- Runs baseline and candidate server packs sequentially in one GitHub Actions job.
- Uses reproducible randomized blocks.
- Starts each run from a clean, controlled archive/world state.
- Captures reliable server metrics, logs, provenance, and host information.
- Preserves raw data and performs paired analysis.
- Produces results an AI agent can inspect without guessing.
- Does not require the user's personal Windows PC.

Once that foundation produces trustworthy server measurements, add workload depth and profiler integration. Only after that should the project expand to local Ryzen-specific measurements, integrated-server testing, and client rendering benchmarks.
