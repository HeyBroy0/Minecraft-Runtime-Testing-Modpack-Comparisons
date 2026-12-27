# Future Test Scope and Local Environment

Load this document when planning local Ryzen measurements, integrated-server/client work, multiplayer, or the next workload beyond the current four dedicated-server scenarios.

## Target local environment

The project context identifies the eventual local test machine as:

| Component | Target |
|---|---|
| Laptop | HP Pavilion Aero 13-be |
| CPU / memory | AMD Ryzen 7 5800U / 16 GB |
| GPU / operating system | Integrated AMD Radeon / Windows 11 Pro (reported build 10.0.26300) |
| Launcher | Portable Prism Launcher |
| Intended play profile | Singleplayer-to-LAN, approximately four players |

A supplied Windows screenshot showed virtualization-based security, a hypervisor, Hypervisor-enforced Code Integrity, and Kernel DMA Protection enabled. That observation does not establish that a particular VM, container, or local runner configuration is ready; verify the intended isolation path directly.

## Local execution constraints

- Keep the first benchmark proof of concept on ephemeral GitHub-hosted runners. Do not install the harness or modify the everyday PC merely to validate the initial workflow.
- If a local runner is introduced, isolate it from everyday files, applications, and Prism instances. Use a dedicated test directory, narrow cleanup paths, and trusted code only; never execute arbitrary pull-request code on a personal machine.
- Keep AC power, OEM/Windows power mode, background activity, and cooling conditions consistent. Record them with run timestamps.
- Capture effective CPU clocks, temperature, utilization, memory pressure, power, and thermal/throttling state where supported. The current host fingerprint and Linux process telemetry do not provide this Windows hardware telemetry.
- Keep benchmark execution exclusive on the worker. Record any background load or invalidating event rather than silently removing an inconvenient observation.
- GitHub-hosted runner results are not measurements of the Ryzen 7 5800U and do not guarantee identical physical hardware across workflow runs.

## Workload roadmap

The active workflow currently supports four dedicated-server workloads: tick-sprint, entity-ai, redstone-clock, and chunk-generation. The following are priorities for deeper or future coverage, not claims of implementation.

| Priority | Workload | Measures and correctness checks | Candidate areas |
|---:|---|---|---|
| 1 | Dense entities, ticking, AI/pathfinding | MSPT distribution/percentiles, entity count, CPU, completed work, behavior | Async and entity/tick optimizations, Lithium-related changes |
| 2 | Fixed villager population, POIs, jobs, activity | MSPT, pathfinding cost, activity and behavior correctness | AI/pathfinding |
| 3 | Redstone, scheduled updates, hoppers, inventories, block entities | MSPT, update/item throughput, CPU, circuit/inventory correctness | Alternate Current, Performance Core, block-entity optimizers |
| 4 | Fixed-seed chunk generation/loading and structures | Chunks/sec, generation time, MSPT, CPU, memory, generated-world validation | C2ME, Fast Noise, Noisium, structure optimizers, SeamlessChunks |
| 5 | Fixed-heap memory/GC and sustained load | Heap, allocation rate, GC pauses, memory trend, MSPT drift, stability | FerriteCore, ModernFix, Java/runtime changes |
| 6 | Repeatable packet workload with connected clients | Packet throughput, application RTT/latency, bandwidth, CPU, tick impact | Krypton, PulseNet |
| 7 | Multiple real clients with defined actions | Server MSPT, networking, per-player effects and action completion | Network and simulation candidates |

Carpet-generated entities can provide controlled server workloads, but they are not substitutes for real client connections. The four current server workloads do not measure real-player packet latency, network bandwidth, client rendering, or player-visible frame pacing.

## Separate future test classes

Keep these classes distinct in the experiment definitions and reports:

- **Dedicated server:** current implementation focus; measures server simulation and server-side resource costs.
- **Real-client networking/multiplayer:** requires a protocol-aware driver that completes Minecraft login/configuration/play and maintains real player sessions. A TCP socket or server-side tick sprint is not a network benchmark. See docs/network-benchmark-harness.md.
- **Client rendering:** requires real client execution and frame-time distributions, including FPS, 1%/0.1% lows, stutter, CPU/GPU and memory.
- **Integrated server/singleplayer:** client and logical server share one process; measure both without conflating rendering and simulation.
- **Local Ryzen runner:** a separate controlled environment with Windows sensor telemetry and explicit filesystem/process isolation.

Each new class needs a bounded hypothesis, deterministic setup, exact version pins, warm-up and measurement windows, a meaningful work unit, correctness/validity rules, and raw artifacts. Do not pool unlike workload classes into one score without a justified weighting model.

## Long-term automation goal

The desired user flow is a few-click campaign: an AI proposes a bounded, justified test matrix; validates exact mod compatibility and dependencies; runs the campaign in a controlled environment; checks run validity; and produces an understandable report with evidence, limitations, and follow-up experiments. Keep this goal separate from current implementation status. The current GitHub-hosted harness is a foundation, not yet an autonomous modpack-testing system.
