# Agent Reference: Implementation, Data, and Tooling

Load this document when changing code/workflows, locating benchmark data, investigating measurement semantics, or evaluating external tools. It is intentionally outside the default AI onboarding brief.

## 1. Implemented execution path

The implementation is a repository-owned orchestration and analysis layer around pinned Minecraft/Fabric server packs.

1. **Build:** `configs/server-build-gluon.json` and `configs/server-build-suite.json` pin Minecraft, Fabric Loader/Installer, Java, dependencies, campaign arms, and mod versions. `scripts/build_server_packs.py` verifies published metadata and configured hashes, builds matched packs, bootstraps a common seeded world, and writes a manifest plus generated runtime matrix.
2. **Validate:** `scripts/validate_matrix.py` checks matrix structure, IDs/references, archive/build inputs, commands, and metric-capture patterns. CI compiles Python and runs unit tests.
3. **Schedule:** `scripts/schedule.py` creates deterministic randomized paired blocks from a seed. Each config appears once per block; workload order is randomized too.
4. **Execute:** `scripts/run-schedule.py` executes observations sequentially through `adapters/server.py`. Every observation gets a fresh server process and isolated copy of the campaign pack/world state.
5. **Collect:** `adapters/server.py` starts the server, waits for readiness, sends setup/measurement commands, parses output, saves logs/JSON, and shuts down. It verifies archive SHA-256 values and safely extracts archives; path traversal and archive links are rejected.
6. **Analyze/report:** `scripts/analyze.py` preserves invalid reasons and reports configuration statistics and paired block differences. `scripts/report.py` renders Markdown; `scripts/runner-timing.py` estimates elapsed time/headroom; `scripts/reliability-study.py` analyzes repeatability across sprint lengths and block-count prefixes.

Campaign configs must run sequentially in one job so comparison arms share the assigned worker. Separate campaign jobs use separate VMs; do not compare their absolute timings directly.

## 2. Repository path map

| Area | Paths | Use |
|---|---|---|
| Workflows | `.github/workflows/validate.yml` | Push/PR validation, compilation, tests, matrix validation, sample schedule. |
| Workflows | `.github/workflows/build-and-benchmark-server.yml` | Recommended matched Fabric pack build and multi-workload campaign. |
| Workflows | `.github/workflows/benchmark-server.yml` | Legacy/manual archive campaign; requires trusted full server-pack archives and checksums. |
| Workflows | `.github/workflows/reliability-study.yml` | Manual sprint-length vs independent-block study. |
| Build definitions | `configs/server-build-gluon.json`; `configs/server-build-suite.json` | Pinned Minecraft 26.3 pack definitions and comparison arms. Check the user-blocklisted Krypton status before suite dispatch. |
| Legacy matrices | `configs/server-matrix.json`; `configs/server-matrix-suite.json`; `configs/example-matrix.json` | Archive-runner templates and sample schema. |
| Runtime | `adapters/server.py`; `adapters/pack_hash.py` | Server lifecycle, safe extraction, checksums, process sampling, persisted-chunk accounting. |
| Scheduler/runner | `scripts/schedule.py`; `scripts/run-schedule.py` | Deterministic scheduling and sequential execution. |
| Build | `scripts/build_server_packs.py` | Resolve pinned server/mod inputs and generate local packs/runtime matrix. |
| Analysis | `scripts/analyze.py`; `scripts/report.py`; `scripts/reliability-study.py`; `scripts/runner-timing.py` | Statistics, Markdown report, reliability analysis, runtime estimates. |
| Dispatch | `scripts/ai-dispatch-request.py`; `scripts/dispatch-benchmark.py`; `scripts/dispatch-reliability-study.py` | Validated AI request parser and local GitHub CLI dispatchers. |
| Host/validation | `scripts/host-info.py`; `scripts/validate_matrix.py` | Host fingerprint and matrix validation. |
| Tests | `tests/` | Scheduling, analysis, pack build, adapter, validation, reliability, and timing tests. |

Inspect the current source before editing. This path map is an index, not a substitute for implementation inspection.

## 3. Workflow distinctions and safety gates

- **Build-and-benchmark:** recommended route for pinned Fabric 26.3 campaigns. It builds packs on an ephemeral Ubuntu 24.04 runner, uses Python 3.12 and Java 25, generates a runtime matrix, and runs selected workloads sequentially. It requires the live Actions variable `MCRT_GUARDIAN_EULA_APPROVED` to equal `true` before checkout, downloads, pack building, or Minecraft launch. Never bypass or change this gate.
- **Legacy archive workflow:** accepts a JSON matrix under `configs/` with trusted HTTPS server-pack archive URLs and real SHA-256 hashes. The checked-in template matrix has placeholders and is not campaign-ready.
- **Reliability workflow:** uses the same pinned build definitions and approval gate, varies the selected scenario across sprint lengths, then runs randomized blocks sequentially.
- **Validation workflow:** runs on pushes to main, pull requests, and manual dispatch. Green validation establishes that code/tests/validation passed; it does not prove Minecraft launched or a benchmark was valid.

Every workflow that can launch Minecraft must check the live approval variable on each run. The parent/legal-guardian process is in [parent-guardian-approval.md](parent-guardian-approval.md).

## 4. Data locations and artifact contract

Curated, versioned Markdown reports are committed under `results/`. Raw campaign outputs are generated on the ephemeral runner and preserved in GitHub Actions artifacts; the repository does **not** commit raw per-run bundles.

A typical build-campaign artifact contains:
- `schedule.json`: seed, workload/config order, blocks, and run IDs.
- `results/raw/host-info.json`: runner/runtime fingerprint.
- `results/raw/r*.json`: one structured observation per attempted run, including validity/failure information and measured metrics.
- `results/raw/r*.server.log`: captured server console output for attempts that start a process.
- `results/raw/execution-summary.json`: planned, successful, failed, and skipped observations plus timing.
- `results/analysis.json` and (build campaign) `results/analysis.md`: derived statistics and rendered report.
- `results/runner-timing.json`: workflow elapsed time and timeout estimates when produced.
- `results/reliability-analysis.json/.md`: reliability-study outputs.
- `results/raw/*.jfr`: optional Java Flight Recorder recordings when enabled.
- `build/server-packs/build-manifest.json` and generated runtime matrices: provenance/fingerprints, not server-pack binaries or worlds.

Actions artifacts currently use 90-day retention. Raw JSON, schedule, server logs, build manifest, and host fingerprint are evidence needed to audit a report. Do not put credentials in tracked config, logs, or artifacts. Server packs and generated worlds are not uploaded.

## 5. Measurement semantics and interpretation

### Work units

- The comparable unit for current sprint-based workloads is requested/completed synthetic ticks.
- TPS is retained as an integer from server output. Derived MSPT is `1000 / TPS`; original rounded MSPT text is retained separately. Six displayed decimals do not imply six-decimal timer accuracy.
- Entity-ticks and observer-block-ticks are nominal exposure proxies, not direct AI-decision or redstone-update counts.
- Chunk requests differ from persisted terrain-chunk deltas. The latter are derived from Anvil region location tables before/after clean shutdown; they are not live generation-event counters or proof of when generation occurred.

### Timing and resource counters

The adapter separates startup, setup, benchmark-command, process, and scheduler elapsed times. On Linux it snapshots the server process tree around the measured command and samples memory/thread counts approximately every 200 ms. Available fields include CPU seconds, RSS, thread count, page-fault/context-switch deltas, and process read/write bytes. Short-lived peaks can be missed.

The merged adapter also captures cgroup-v2 interval data where available: CPU quota, effective cpuset, CPU usage, CFS throttling, CPU pressure, memory limit/use, memory pressure, and OOM-event deltas. These describe runner allocation/pressure; they are not per-thread CPU accounting.

Host fingerprinting records available OS, architecture, CPU, memory, Java/Python, and runner metadata. It does not provide continuous temperature, effective-clock, or power telemetry.

### Profiling and statistical unit

JFR is optional and disabled by default. Use separate diagnostic passes because profiling can alter performance. Keep settings identical across arms when comparing profiles; do not mix profiled and unprofiled primary measurements.

The randomized block—not an individual tick, packet, JFR event, or within-process sample—is the independent repetition unit. Pair candidate and baseline within workload/block. Keep workloads separate. Report counts, invalid reasons, medians, MAD, ranges, per-block paired changes, and uncertainty only when sample size supports it.

Direct p50/p95/p99/max tick latency and direct counters for AI decisions/pathfinding, redstone updates/pulses, and timed-interval chunk-generation events remain instrumentation gaps.

## 6. Existing and candidate tools

The repository owns its scheduler, server adapter, pack builder, validation, result schema, and paired analysis. It reuses maintained GitHub Actions for checkout, language/runtime setup, and artifact upload. No external Minecraft benchmark engine is integrated.

| Tool | Potential role | Current decision and caveat |
|---|---|---|
| [Mc-benchmark](https://github.com/rocky59487/Mc-benchmark) | Client/server scenarios, randomized runs, statistics, mod resolution, exports, Fabric adapters. | Worth re-evaluating; inspected Fabric adapter targeted MC 1.21.1, not 26.3. Recheck compatibility, Actions behavior, and license at chosen revision. |
| [mc-bench](https://github.com/NONPLAYT/mc-bench) | Server setup, entity/chunk scenarios, bot load, per-tick metrics. | Paper-family focus; workload-design reference, not a Fabric runner. |
| [MCMark](https://github.com/Camawama/MCMark) | Warm-up, chunk/entity/item/redstone and client-rendering scenarios. | Inspected version targeted Forge 1.20.1; reference only. |
| [swagbench-forge](https://github.com/swagsystems/swagbench-forge) | Dedicated-server workloads and subsystem timing. | Forge 1.18.2; reference only. |
| [mc-server-benchmark](https://github.com/Aero-Seira/mc-server-benchmark) | Experimental server instrumentation. | Inspected Fabric support targeted 1.21.1; selectively inspect, not a 26.3 integration. |
| [MC-Runtime-Test](https://github.com/headlesshq/mc-runtime-test), [HeadlessMC](https://github.com/headlesshq/headlessmc) | Headless client launch and GameTest in CI. | Possible functional/client automation; not server load generation. Recheck current version support. |
| [Spark](https://spark.lucko.me/) | CPU, tick, and memory diagnostics. | Profiler only; not a scheduler/workload generator. Verify exact Fabric 26.3 build. |
| [Fabric Carpet](https://github.com/gnembon/fabric-carpet) | Repeatable world setup and server commands. | Potential workload utility; pin compatible release and keep common to all arms. |
| MineBench; [BenchBurner](https://modrinth.com/mod/benchburner/); [Prism Launcher](https://prismlauncher.org/) | Client benchmark, telemetry, future local launcher context. | APIs/version support/CI suitability not yet verified for integration. |

### Adoption gates

1. Inspect maintenance, dependencies, license, contribution model, and exact revision; pin a release or commit.
2. Prove exact Minecraft 26.3 + Fabric support and resolve every required dependency. Another release's compatibility is not evidence.
3. Run preflight and a short scenario on the intended hosted runner.
4. Repeat identical configs and inspect warm-up, variance, metadata, and failure handling.
5. Measure probe/profiler overhead and keep it consistent.
6. Prefer a pinned upstream dependency; fork only for essential changes and where licensing permits.
7. Retire custom components only after the replacement is proven end to end.
