# Dimension, island, and lighting parallel workload designs

## Status and compatibility

This document and `configs/parallel-workload-designs.json` define design-only workload specifications. The server adapter now supports pinned mod overlays, startup worker-count verification, warm-up telemetry collection, cgroup preflight, per-thread CPU deltas, and strict workload-completion event validation. The exact Minecraft world fixtures and the in-server instrumentation that emits direct work counters/correctness barriers are still missing. Passing the design-spec tests is not a gameplay integration test.

- **Worldthreader 3.2.0 Fabric** lists Minecraft 26.3 support. It ticks dimensions on separate threads and synchronizes dimension progression at a barrier. It may fall back to serial execution; runtime evidence of separate dimension tasks and worker overlap is required before calling an observation multithreaded. Version: [Modrinth 26.3 build](https://modrinth.com/mod/worldthreader/version/hqEvFrrM).
- **Fabrolia** describes region/island-based parallel ticking, but the currently listed Fabric files target Minecraft 26.4/26.4.1. The repository's active build matrix is Minecraft 26.3, so Fabrolia is blocked until a compatible 26.3 build is verified or the project deliberately upgrades its entire matched matrix. Do not silently mix 26.4 and 26.3 arms. See [Fabrolia project](https://www.curseforge.com/minecraft/mc-mods/fabrolia) and [available files](https://www.curseforge.com/minecraft/mc-mods/fabrolia/files/all).
- **ScalableLux 0.3.0-alpha.0.7** lists a Fabric 26.3 build, but it is a lighting engine rather than a general dimension/region tick scheduler. Use light-transition workloads only. See [26.3 file](https://www.curseforge.com/minecraft/mc-mods/scalablelux/files/8895516).

## Candidate version pins for the initial 1/2/3/4 worker campaigns

The first worker-scaling plan is recorded in `configs/cpu-scaling-campaign-plan.json` and is intentionally separate from the dimension/island experiments.

- **C2ME:** `0.4.2-alpha.0.134+26.3`, Modrinth version `JlCCrfKD`. The published project page documents the C2ME role as chunk generation, I/O, and loading; its benchmark notes identify `globalExecutorParallelism` as the configurable worker setting. This remains an alpha devbuild, so check crashes and completion correctness before interpreting performance. [Version](https://modrinth.com/mod/c2me-fabric/version/0.4.2-alpha.0.134%2B26.3) · [project benchmark/config notes](https://modrinth.com/mod/c2me-fabric).
- **Async:** `0.2.6-hotfix+alpha-26.3`, Modrinth version `5tXWKEUf`. Configure `maxThreads`; its official project documentation describes Async as experimental alpha and exposes worker stats and separate experimental asynchronous random ticks. Keep entity AI and random ticks as separate scenarios. [Version](https://modrinth.com/mod/async/version/5tXWKEUf) · [source and configuration](https://github.com/AxalotLDev/Async).

The proposed schedule uses four settings (1, 2, 3, 4), eight paired blocks, and one fresh server process per observation. Each of the three workloads gets its own sequential workflow: C2ME chunk generation (32 observations), Async entity AI (32), and Async random ticks (32), 96 total. The one-worker configuration is the within-mod scaling baseline; this design does not include a vanilla-without-mod control.

Both candidates are alpha releases. A profile-specific config overlay and runtime verification are mandatory: for every observation, record the requested setting, effective pool size from mod diagnostics, observed worker threads, and cgroup cpuset/quota. Do not treat OS peak thread count as proof that the candidate's worker pool was configured or saturated.

## ScalableLux version note

The currently listed Fabric 26.3 candidate is `0.3.0-alpha.0.7` (CurseForge file `9846025`), not the earlier `0.3.0-alpha.0.6` devbuild. Pin and checksum-verify the actual artifact during a pack-builder proof; keep the workload restricted to lighting transitions, not general dimension/region ticking. [File page](https://www.curseforge.com/minecraft/mc-mods/scalablelux/files/9846025).

## Worldthreader: across-dimension ticking

The concurrency factor is the number of concurrently ticking dimensions, not a worker-count knob. Use Overworld, Nether, and End; test levels 1, 2, and 3. Keep the same dimension set order and world seed in every paired block.

Use two distinct load models because they answer different questions:

1. **Fixed total work:** 36 matched entities total, distributed evenly across active dimensions (36, 18, or 12 per dimension at 1/2/3 dimensions). This estimates the effect of changing concurrency opportunities while holding total declared entity exposure constant.
2. **Fixed work per dimension:** 12 matched entities in each active dimension (12, 24, or 36 total). This measures aggregate capacity as independent dimensions are added; total work intentionally increases.

The initial fixture can reuse the existing villager population pattern, but entity count is only exposure. A valid performance outcome needs direct action/path-step completion counts or another deterministic per-dimension work counter. The existing `/tick sprint` and summon acknowledgements alone are not a physical entity-AI throughput metric.

Required evidence per observation:

- Exact loaded-dimension set and per-dimension entity/fixture manifest.
- Per-dimension tick completion barrier and equal requested/actual work.
- Direct completed action count, no duplicate/missing actions, and deterministic final-state hashes.
- A cross-dimension interaction check (for example, portal/teleport plus shared scoreboard/state update) to detect broken synchronization.
- Worker-thread CPU and overlap evidence, plus cgroup cpuset/quota, CPU pressure and throttling.

Run vanilla Fabric baseline versus Worldthreader 3.2.0 with eight randomized paired blocks per workload model. Keep the 1/2/3 dimension levels separate scenarios; do not pool them into a single score.

## Fabrolia: independent world-region islands

Fabrolia's concurrency unit is an island/region. Use one dimension initially and test 1, 2, 4, and 8 spatially separated islands. Give each island an equivalent deterministic workload (entities/AI plus selected block-entity or scheduled-tick activity) and capture per-island and aggregate output.

Do not pick island spacing by guess. First inspect the exact Fabric build's region size, island formation/merge rules, and diagnostics. Runtime evidence must show that the intended islands have distinct region identifiers throughout the measured interval. If regions merge, fall back to serial execution, or interact across ownership boundaries, mark that observation invalid for the intended independent-island experiment.

Use two distinct load models:

- **Fixed work per island:** 12 equivalent entities per island. This is an aggregate capacity curve; total work rises with island count.
- **Fixed total work:** 24 entities total, distributed 24/12/6/3 at 1/2/4/8 islands. This holds declared total entity exposure constant while changing spatial concurrency.

Eight islands on a four-vCPU runner create more concurrency domains than CPU allocations. This is a region-task oversubscription/load test, not evidence of eight-core scaling. Keep the actual worker-pool setting, active worker count, cgroup cpuset, CPU quota, queue delay/backlog, and worker CPU separate.

Only start this workload after a 26.3-compatible Fabric release is pinned and validated. Current published Fabrolia files are for 26.4/26.4.1, while this repository's existing comparison packs target 26.3.

## ScalableLux: parallel light updates

Use a separate lighting benchmark, not a region-ticking benchmark. Trigger a deterministic, fixed set of light transitions across 1, 2, and 4 independent loaded light-update regions. Record all requested/completed transitions and a final light-state hash against a serial reference. Run the same generation/lighting state in every arm and keep pure lighting updates separate from concurrent chunk generation.

The version candidate currently listed for 26.3 is alpha. Pin its full artifact hash and effective parallel-light configuration before execution. ScalableLux must remain a distinct lighting-transition workload with its own direct light-update counter and final light-state hash; do not merge its results into Worldthreader dimension or Fabrolia region/island ticking.

## Warm-up and paired analysis

Use the [warm-up protocol](warmup-measurement-protocol.md): fixed 300-second representative warm-up, 30-second windows, three stable windows within 5% throughput variation and non-growing queue when queue data exists, then a 120-second post-warm-up measurement in the same process. Keep first-minute work, first-five-minute work, time-to-steady-state, and post-warm-up throughput as separate outcomes.

Use eight randomized paired blocks per workload model. The block is the independent unit. Keep all arms in a block on the same runner class; record cgroup CPU quota and effective cpuset at the start and end of each observation. A worker pool setting or peak thread count is not proof of CPU availability or useful parallel work.

## Validation boundary

The new JSON workload definitions are checked for factor levels, fixed-total arithmetic, fixed-per-domain arithmetic, runner limits, block count, and explicit compatibility status. These checks validate design consistency only. They do not prove that a mod loads, that region/dimension workers overlap, or that game-level work counters pass. Those require the mod artifacts, runtime config/commands, fixture builder, adapter instrumentation, and an integration test on the exact server pack.


## Consolidated parallel campaign plan

The follow-on branch adds [parallel-mod-campaign-plan.json](../configs/parallel-mod-campaign-plan.json), which defines vanilla-versus-candidate workloads for C2ME generation/loading, Async entity AI/random ticks, Worldthreader dimension workloads, and ScalableLux light updates. The plan remains non-executable until exact-version emitters, fixture builders, correctness barriers, and live smoke tests pass.
