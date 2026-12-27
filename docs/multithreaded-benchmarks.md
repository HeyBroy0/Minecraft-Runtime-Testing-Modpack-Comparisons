# Multithreaded workload and CPU-scaling protocol

> Design reference for main-thread pressure and mod worker-pool scaling. No multithreaded mod-scaling campaign has been launched.

## What the current runner provides

The standard public GitHub-hosted ubuntu-24.04 runner exposes **4 vCPUs, 16 GB RAM, and 14 GB SSD**. Each standard runner is a fresh VM. The one-CPU ubuntu-slim runner is a container on a shared VM and is not appropriate for detailed CPU scaling.

Existing captures show `os.cpu_count() = 4`. Process-tree CPU seconds divided by measured wall time reached roughly 2.4–3.1 CPU-core equivalents. This proves aggregate multi-CPU process activity, not which Java thread did the work or how busy Minecraft's Server thread was.

The dedicated server has a central Server thread responsible for the primary tick loop. Other work may run on mod worker pools, JVM compiler threads, and garbage-collection threads. More workers cannot parallelize a serial main-thread section.

## Candidate: C2ME chunk-generation scaling

C2ME is the first candidate because its purpose is concurrent chunk management and chunk performance.

Candidate pin for the first experiment:
- Minecraft 26.3 / Fabric / Java 25.
- C2ME Fabric 0.4.2-alpha.0.134+26.3, pinned by exact artifact and SHA-256; this is an alpha build.
- Pin Fabric API and every dependency; do not resolve latest versions.
- Change only `config/c2me.toml` key `globalExecutorParallelism`.
- Verify the effective worker-pool setting from startup output for every observation.

Treat **cold generation**, **save/persistence flush**, and **warm reload** as separate measured phases. Begin with a clean checksum-verified world snapshot and a fixed target coordinate set. Require a completion barrier for every target chunk, a coordinate-set fingerprint, and (where meaningful) a deterministic content digest. The current 225-chunk force-load acknowledgement and 1,152 newly occupied Anvil region-table entries are proxies, not exact completion counts or timed chunk-generation rates. Keep warm-up outside the measured generation interval.

The original proposal uses eight randomized paired blocks: five settings × eight blocks = 40 fresh server observations. Increase the pilot region if 225 chunks do not saturate the worker pool.

## Thread-count matrix

| Configured worker count | Meaning on a 4-vCPU standard runner |
|---:|---|
| 1 | Single-worker control |
| 2 | Partial CPU parallelism |
| 4 | Approximately matches available logical CPUs |
| 8 | 2× oversubscription; contention/queue-overhead test |
| 16 | 4× oversubscription; stress test, not 16-core scaling |

The 1-worker setting is the relative-speedup baseline; an optional no-C2ME baseline is a different configuration. A real 8/16-vCPU scaling curve requires a runner or controlled host with that verified allocation. Check both effective cpuset and CPU quota; do not infer available CPU capacity from `os.cpu_count()` alone.

## Other candidate workload designs

These designs were specified in the open [PR #9](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/9). They are planning references, not merged implementations or launched campaigns.

| Candidate | Separate workload(s) and correctness evidence |
|---|---|
| **Async** | Entity AI and asynchronous random ticks as separate scenarios. Count AI/pathfinding work and deterministic random-tick state transitions; entity counts alone are insufficient. |
| **Worldthreader** | Mixed workloads across one, two, and three dimensions; verify synchronization and cross-dimension correctness. This parallelizes dimension ticks. |
| **Fabrolia** | First test multiple separated islands/regions within one dimension; test cross-dimension coupling separately. This is not the same concurrency model as Worldthreader. |
| **ScalableLux** | Lighting-update stress and lighting during chunk generation; verify final light-state correctness. |
| **C2ME** | Cold chunk generation, persistence/save flush, and warm reload must remain distinct phases. |

Do not combine overlapping parallel-tick mods in the first pass. Establish standalone correctness and performance for each candidate before justified combination tests. Pin exact artifacts, dependencies, and configs; verify the effective worker-pool size at runtime.

## CPU and main-thread instrumentation

### Primary, low-overhead metrics

Collect cgroup-v2 measurements for every observation, including non-JFR runs:
- effective CPU quota and cpuset;
- cgroup CPU usage and CFS throttled periods/time;
- CPU pressure totals/averages;
- memory limit/current use, memory pressure, and OOM-event deltas.

These show whether a job hit its allocation or experienced CPU/memory pressure. Enforce a preflight check in the runner for requested worker counts; documentation-only checks are insufficient.

### Diagnostic per-thread profile

For a separate diagnostic subset, use JFR to collect `jdk.CPULoad`, `jdk.ThreadCPULoad` (for example, 500 ms sampling during a sufficiently long interval), thread names/method samples, GC, and compilation events. JFR sampling is diagnostic, not exact accounting, and can perturb timing; exclude it from primary comparisons.

Group thread CPU by Server thread, candidate mod workers, GC/compiler threads, and other threads. OS-level per-thread counters are preferable for primary accounting where feasible.

### Metrics to report

- Main-thread CPU utilization; p50/p95/p99/max tick duration and threshold exceedances.
- Worker CPU seconds and maximum individual worker share; main-thread share of total server CPU.
- Process-tree CPU seconds and effective cores used.
- Cgroup CPU throttled time/periods and CPU/memory pressure.
- Completed chunks/second and CPU seconds per completed chunk.
- Task queue delay/backlog, completed tasks, failures, and work-equivalence.

The objective is completed useful work with a responsive main thread—not maximum thread count. Avoid excess context switching, queue contention, GC pressure, and quota throttling.

## Analysis and launch preconditions

Use randomized paired blocks with one observation per setting per block. The block—not individual thread samples—is the independent statistical unit. Report median throughput, paired speedup versus the 1-worker baseline, block-bootstrap intervals, parallel efficiency, thread CPU shares, resource pressure, and work-equivalence. Do not pool JFR samples as independent runs or compare oversubscribed 8/16-worker runs with true 8/16-vCPU results.

Before any scaling campaign:
1. Enforce and record effective cpuset/quota preflight.
2. Obtain correctly sized runners for true 8/16-vCPU points.
3. Implement direct chunk completion/persistence, AI/pathfinding, random-tick, and redstone pulse/update counters.
4. Pin candidate artifacts/dependencies/configs and verify effective pool sizes.
5. Add per-thread CPU and queue/backlog accounting.
6. Pilot each workload long enough to saturate its worker pool.

