# Multithreaded workload and CPU-scaling protocol

> Proposal for measuring server main-thread pressure and mod worker-pool scaling. This is a design, not a completed benchmark.

## What the current runner provides

The standard public GitHub-hosted ubuntu-24.04 runner exposes **4 vCPUs, 16 GB RAM, and 14 GB SSD**. Each standard runner is a fresh VM. The one-CPU ubuntu-slim runner is a container on a shared VM and is not the right choice for detailed CPU scaling.

The existing captures show os.cpu_count() = 4 on all three long campaigns. Process-tree CPU seconds divided by measured wall time reached roughly 2.4–3.1 CPU-core equivalents. That proves the Java process tree already executes work across multiple CPUs. It does not reveal which Java thread did the work.

A Java dedicated server still has a central Server thread responsible for the primary tick loop. Other work can run on worker pools, such as C2ME asynchronous chunk tasks, plus JVM compiler and garbage-collection threads. More workers cannot make a serial main-thread section parallel.

## Candidate: C2ME chunk-generation scaling

Use C2ME because its purpose is concurrent chunk management and chunk performance, making it a better test of worker-pool scaling than an empty tick-sprint.

Candidate pin for the first experiment:
- Minecraft 26.3 / Fabric / Java 25.
- C2ME Fabric 0.4.2-alpha.0.134+26.3, pinned by exact artifact and SHA-256.
- Treat this as an alpha build, not a stable release.
- Pin Fabric API and all other dependencies; do not allow latest-version resolution.
- Change only config/c2me.toml key globalExecutorParallelism.

The C2ME maintainers describe globalExecutorParallelism as controlling thread allocations and usually affecting C2ME's executor thread count. The default is computed from CPU and memory conditions; excessively high values can create memory pressure or slow other tasks, while too-low values can slow world generation. Verify the actual effective value from server startup output for every run; do not assume writing the file guarantees it was honored.

## Thread-count matrix

| Configured worker count | Meaning on a 4-vCPU standard runner |
|---:|---|
| 1 | Single-worker control |
| 2 | Partial CPU parallelism |
| 4 | Approximately matches available logical CPUs |
| 8 | Oversubscribed by 2×; measures contention/queue overhead |
| 16 | Oversubscribed by 4×; stress test, not 16-core scaling |

Use eight randomized paired blocks initially: 5 settings × 8 blocks = 40 fresh server observations. The 1-thread setting is the baseline for relative speedup; an optional no-C2ME baseline can be reported separately as a different configuration.

These tests can show the optimum executor size for a 4-vCPU machine. They cannot establish true 8- or 16-core scaling. GitHub larger runners are available only to organizations and enterprises on GitHub Team or GitHub Enterprise Cloud, and are paid. A real 16-vCPU scaling curve therefore requires a suitable larger runner or a controlled 16-vCPU/self-hosted machine.

## Workload design

The current chunk workload force-loads 225 chunks and then runs a tick sprint. Its chunks_force_loaded=225 is a command acknowledgement; newly_persisted_region_chunks=1152 is a coarse Anvil region-table proxy. Neither is a precise per-chunk completion barrier.

For the thread-scaling test:
1. Start from a clean, checksum-verified world snapshot for every observation.
2. Select the same target chunk region and world seed.
3. Queue chunk generation/loading with the same command for every setting.
4. Wait until every target chunk reaches a defined completed/full status; record the exact count and coordinate-set fingerprint.
5. Record warm-up separately; do not include it in the measured generation rate.
6. Stop the measurement only after the completion barrier passes.
7. Save the world and compare the exact newly generated chunk-coordinate set; if content equivalence is meaningful, also compare a deterministic digest.

Start with the 225-chunk region for a pilot. If it completes too quickly to saturate the worker pool, increase the region size before the full eight-block matrix. Do not infer chunk throughput from the tick-sprint TPS message.

## CPU and main-thread instrumentation

### Primary, low-overhead metrics

The benchmark adapter now adds cgroup-v2 measurements around each measured interval:
- effective CPU quota and cpuset CPU count;
- cgroup CPU usage and CFS throttled periods/time;
- CPU pressure totals/averages;
- memory limit/current and memory pressure/OOM event deltas.

These indicate whether the job hit its CPU quota or experienced CPU/memory pressure. They should be collected for every observation, including non-JFR runs.

### Diagnostic per-thread profile

For a separate diagnostic subset, enable JFR and explicitly collect:
- jdk.CPULoad;
- jdk.ThreadCPULoad with a shorter sampling period (for example 500 ms) during a sufficiently long measurement;
- thread names and method samples;
- garbage collection and compilation events.

JDK 25 jfr configure supports per-event periods. The standard profile configuration's thread CPU-load interval is too coarse for a sub-second sprint; use a custom diagnostic JFC and a 30–60 second measured interval. JFR sampling is diagnostic, not exact CPU accounting, and can perturb timing; keep it out of primary comparisons.

Aggregate CPU by named thread group:
- Server thread — main tick-loop CPU share;
- C2ME worker threads — chunk task CPU share;
- GC/compiler threads — JVM housekeeping and JIT overhead;
- other threads — I/O and background activity.

### Metrics to report

- Main-thread CPU utilization and p50/p95/p99 tick duration.
- Sum of worker-thread CPU seconds and maximum individual worker share.
- Main-thread share of total server CPU.
- Total process-tree CPU-seconds and effective CPU cores used.
- Cgroup CPU throttled time, throttled periods, CPU pressure, memory pressure.
- Completed chunks/second and CPU-seconds per completed chunk.
- Task queue delay/backlog, failures, and work-equivalence.

The objective is not to maximize the thread count. It is to increase completed useful work while keeping the main thread responsive and avoiding excess context switching, queue contention, GC pressure, and quota throttling.

## Analysis

Use randomized blocks, with one observation for each thread setting in every block. The block—not each thread sample—is the independent statistical unit.

For each setting, report:
- median throughput and paired speedup versus the 1-thread baseline;
- bootstrap confidence intervals resampled by block;
- parallel efficiency = speedup / configured worker count;
- worker CPU utilization and main-thread CPU share;
- resource pressure and work-equivalence.

Do not pool JFR samples as independent benchmark repetitions. Do not compare 8/16-worker results on a 4-vCPU runner with real 8/16-vCPU results.

## Status

Not yet launched. The C2ME version/config must be pinned and validated, the completion barrier must be implemented, and the cgroup/acknowledgement branch must pass CI before dispatching the scaling matrix.
