# Parallel mod campaign rollout

## What this branch adds

- C2ME and Async overlay templates include 8- and 12-worker settings alongside 1/2/3/4.
- The CPU plan separates worker-pool size from runner CPU allocation. The 8-vCPU and 16-vCPU profiles require custom runner labels; 12 mod workers run on 16 available vCPUs, not a 12-vCPU host.
- A consolidated plan defines vanilla-versus-candidate experiments for C2ME generation and loading, Async entity AI and random ticks, Worldthreader dimension workloads, and ScalableLux lighting updates.
- A preflight workflow validates the plan and uploads a readiness artifact. It does not launch Minecraft or create performance measurements.
- A full-modpack lock schema defines exact versions, runtime side, source identity, and JAR hashes needed for reproducible compatibility tests.

## Execution status

**No new parallel performance campaign is executable yet.** Each workload remains explicitly blocked until its exact-version in-server emitter, fixture, completion barrier, correctness hashes, and live smoke test exist. The adapter must continue rejecting absent or fabricated telemetry.

The preflight workflow validates plan structure, immutable candidate pins, overlay templates, CPU profile arithmetic, and tests. It does not prove a mod loads in Minecraft. A future campaign workflow must consume a generated runtime matrix, apply the selected overlay, verify effective worker pools, pass cgroup quota/cpuset/affinity checks, collect the strict telemetry stream, and upload raw observations plus paired analysis.

## Planned comparisons

| Family | Workloads | Concurrency factor |
|---|---|---|
| C2ME | Cold fresh-chunk generation; pre-generated chunk load/unload | `globalExecutorParallelism` worker pool |
| Async | Villager AI/pathfinding; random-tick state transitions | `maxThreads` worker pool |
| Worldthreader | Villager AI; block-entity transfers; random ticks across dimensions | 1/2/3 concurrently ticking dimensions; no invented worker-count knob |
| ScalableLux | Controlled light transitions; separate lighting/worldgen interaction | Measured light-task activity and vCPU allocation; no assumed worker-count knob |

Worldthreader and ScalableLux must not be forced into a fictitious one-thread-per-core factor. Their reports should use observed worker-thread CPU and actual task overlap.

## Measurement contract

Each observation starts a fresh server from an equivalent fixture. Setup is untimed and must finish before the 300-second workload warm-up. Warm-up is ten contiguous 30-second windows. Convergence requires three consecutive throughput windows within 5%, non-growing queue depth when available, and a JIT compilation plateau when the JVM exposes `CompilationMXBean`. JIT data must be labelled unavailable—not passed—when unsupported. The observation then uses a separate 120-second post-warm-up interval.

MSPT must come from actual server tick execution-duration samples, never TPS reciprocals or nominal tick periods. Chunk generation uses completed chunks/second as its primary metric; chunk loading is a separate pre-generated-world experiment. Workload counters, correctness checks, and hashes are in [parallel-mod-campaign-plan.json](../configs/parallel-mod-campaign-plan.json).

Retain every attempt and invalid reason; compare vanilla and candidate within randomized blocks; report paired differences, effect sizes, uncertainty, runner drift, and multiplicity controls. Do not remove individual slow ticks inside a run.

## Full modpack compatibility

[docs/mod-inventory.md](mod-inventory.md) lists names and research questions, not a reproducible pack definition. A full compatibility test requires `configs/full-modpack-lock.json`, with exact Minecraft/loader/Java versions and every mod ID/version, client/server/both side, source project/version or file ID, filename, and SHA-256. Validate the server-side subset on a dedicated server and the client subset in a real client launch; a server startup test alone does not prove client compatibility. Keep the user-confirmed Krypton exclusion.

## Similar-project methodology used

This plan borrows measurement principles, not implementation code, from [mcbench's methodology](https://github.com/rocky59487/Mc-benchmark/blob/main/docs/METHODOLOGY.md): separate setup/warm-up/measurement, use measured tick execution time rather than TPS, monitor JIT convergence when available, randomize/interleave variants, preserve invalid runs, and distinguish inconclusive evidence from insufficient data.

The C2ME scenarios follow the distinction in [mcbench's server scenarios](https://github.com/rocky59487/Mc-benchmark/tree/main/scenarios/server): fresh generation and pre-generated load/unload are different workloads. The ScalableLux workload is light-update-focused, consistent with the [ScalableLux project](https://modrinth.com/mod/scalablelux), not a generic world-generation proxy.

## Authorization and workflow use

The new preflight workflow validates files and uploads a plan artifact only; it does not download server JARs or launch Minecraft. Any future workflow that builds or launches a Minecraft server must keep the existing `MCRT_GUARDIAN_EULA_APPROVED=true` fail-closed check before checkout, downloads, or server launch.
