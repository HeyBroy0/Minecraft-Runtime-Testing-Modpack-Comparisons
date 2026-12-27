# Agent Reference: Implementation, Data, and Tooling

Load this document when changing code or workflows, locating benchmark data, investigating measurement semantics, or evaluating external tools. It is intentionally outside the default AI onboarding brief.

## 1. Implemented execution path

The current implementation is a thin, repository-owned orchestration and analysis layer around pinned Minecraft/Fabric server packs.

1. **Build inputs:** configs/server-build-gluon.json and configs/server-build-suite.json pin Minecraft, Fabric Loader, Fabric Installer, Java, common dependencies, campaign arms, and mod versions. scripts/build_server_packs.py resolves/downloads inputs, checks published metadata and file hashes where configured, builds matched packs, bootstraps a shared seeded world per campaign, and writes a build manifest plus a generated runtime matrix.
2. **Validate:** scripts/validate_matrix.py checks matrix structure, IDs, references, archive/build inputs, commands, and metric capture patterns. The CI workflow also compiles Python and runs the unittest suite.
3. **Schedule:** scripts/schedule.py makes deterministic randomized blocks from a supplied seed. Each configuration appears once per block; workload order is also randomized. Workload selectors accept all or a comma-separated list.
4. **Execute:** scripts/run-schedule.py executes every scheduled observation sequentially through adapters/server.py. Each observation gets a fresh server process and isolated copy of the campaign pack/world state.
5. **Collect:** adapters/server.py starts the server, waits for its readiness marker, sends setup/measurement commands, parses configured output, saves logs and JSON, and shuts down. It verifies archive SHA-256 values and safely extracts archives; path traversal and archive links are rejected.
6. **Analyze/report:** scripts/analyze.py preserves invalid-run reasons and reports per-configuration statistics plus paired block-level differences. scripts/report.py renders a readable Markdown report. scripts/runner-timing.py estimates elapsed time and timeout headroom. scripts/reliability-study.py analyzes paired repeatability across sprint lengths and block-count prefixes.

The workflow is intentionally a single job per campaign. Do not fan configurations out into separate jobs: the comparison arms must execute sequentially on the same assigned worker. Separate campaigns can run on separate workers, but absolute values across workers are not directly comparable.

## 2. Repository path map

| Area | Paths | Use |
|---|---|---|
| Workflows | .github/workflows/validate.yml | Push/PR validation, compilation, tests, template validation, sample schedule. |
| Workflows | .github/workflows/build-and-benchmark-server.yml | Recommended matched Fabric pack build and multi-workload campaign. |
| Workflows | .github/workflows/benchmark-server.yml | Legacy/manual archive-based campaign; requires complete trusted server-pack archives and checksums. |
| Workflows | .github/workflows/reliability-study.yml | Manual sprint-length versus independent-block study. |
| Build definitions | configs/server-build-gluon.json; configs/server-build-suite.json | Pinned 26.3 pack definitions and comparison arms. |
| Legacy run matrices | configs/server-matrix.json; configs/server-matrix-suite.json; configs/example-matrix.json | Archive runner templates and sample schema. |
| Runtime | adapters/server.py; adapters/pack_hash.py | Server lifecycle, safe extraction, checksums, process sampling, persisted-chunk accounting. |
| Scheduler/runner | scripts/schedule.py; scripts/run-schedule.py | Deterministic schedule and sequential run execution. |
| Build | scripts/build_server_packs.py | Resolve pinned server/mod inputs and generate local packs/runtime matrix. |
| Analysis | scripts/analyze.py; scripts/report.py; scripts/reliability-study.py; scripts/runner-timing.py | Statistics, human-readable report, reliability analysis, runtime estimates. |
| Host/validation | scripts/host-info.py; scripts/validate_matrix.py | Host fingerprint and matrix validation. |
| Tests | tests/ | Unit tests for scheduling, analysis, pack building, adapter behavior, matrix validation, reliability analysis, and runner timing. |

Inspect the current file before editing it. This path map is an index, not a substitute for source inspection.

## 3. Workflow distinctions and safety gates

- **Build-and-benchmark workflow:** recommended path for the pinned Fabric 26.3 campaigns. It builds pack directories locally on an ephemeral Ubuntu 24.04 runner, uses Python 3.12 and Java 25, generates a runtime matrix, and runs selected workloads sequentially. It requires the repository Actions variable MCRT_GUARDIAN_EULA_APPROVED to equal true before checkout, downloads, or launch. The parent/legal-guardian approval process is documented in docs/parent-guardian-approval.md. Never bypass or change this gate.
- **Legacy archive workflow:** accepts a JSON matrix under configs/ containing trusted HTTPS server-pack archive URLs and real SHA-256 hashes. The checked-in template matrix has placeholder values and is not campaign-ready.
- **Reliability workflow:** uses the same pinned build definitions and approval gate, expands the selected scenario across multiple sprint lengths, then runs the randomized blocks sequentially.
- **Validation workflow:** runs on pushes to main, pull requests, and manual dispatch. A green validation run establishes that the checked-in Python tests and validations passed; it does not establish that Minecraft launched or a benchmark was valid.

Server packs and generated worlds stay on the temporary runner. They are not uploaded as artifacts. Only the build manifest, generated matrix, schedule, logs, measurements, analysis, and optional diagnostics are uploaded.

## 4. Data locations and artifact contract

Generated campaign files are runtime outputs, not checked-in source data. The repository does not keep a committed results/ directory.

A typical Actions artifact contains:

- schedule.json — seed, workload/configuration order, blocks, and run IDs.
- results/raw/host-info.json — runner and runtime fingerprint.
- results/raw/r*.json — one structured observation per attempted run, including validity/failure information and measured metrics.
- results/raw/r*.server.log — captured server console output for attempts that start a process.
- results/raw/execution-summary.json — planned, successful, and failed observation counts and execution timing.
- results/analysis.json and, for the build campaign, results/analysis.md — derived statistics and rendered report.
- results/runner-timing.json — workflow elapsed time and cautious timeout estimates when produced.
- results/reliability-analysis.json and results/reliability-analysis.md — outputs of the reliability-study workflow.
- results/raw/*.jfr — optional Java Flight Recorder recordings when explicitly enabled.
- build/server-packs/build-manifest.json and generated runtime matrices — provenance and fingerprints, not the server-pack binaries/worlds.

Actions artifacts currently use 90-day retention. Treat the raw JSON, schedule, server logs, build manifest, and host fingerprint as the evidence needed to reproduce or audit a report. Reports are derived views, not replacements for raw observations. Do not place credentials in tracked configuration, logs, or artifacts.

## 5. Measurement semantics and interpretation

### Work units

- The common comparable unit for the current sprint-based workloads is requested/completed synthetic ticks.
- TPS is retained as an integer from the server output. Derived MSPT is calculated as 1000 / TPS; the server's original rounded MSPT text is retained separately. Six displayed decimal places improve arithmetic presentation but do not create six-decimal timer accuracy.
- Entity-ticks (entity count multiplied by requested ticks) and observer-block-ticks (observer count multiplied by requested ticks) are nominal workload-exposure proxies, not direct counts of AI decisions or redstone updates.
- Chunk-generation requests are distinct from the persisted terrain-chunk delta. Persisted counts are derived from Anvil region location tables before/after clean shutdown; they are not live generation-event counters and do not prove exactly when generation occurred.

### Timing and resource counters

The adapter distinguishes startup, workload setup, benchmark-command duration, full adapter/process duration, and scheduler-level elapsed time. On Linux it snapshots the server process tree around the measured command and samples memory/thread counts approximately every 200 ms. Available fields include CPU seconds, RSS, thread count, page-fault deltas, context-switch deltas, and process read/write byte deltas. Some short-lived peaks can be missed by sampling. Process counters are not a replacement for continuous hardware sensor telemetry.

Host fingerprinting records available OS, architecture, CPU, memory, Java/Python, and runner metadata. It does not provide continuous temperature, effective-clock, power, or throttling telemetry.

### Profiling and statistical unit

JFR is optional and disabled by default. Use it for separate diagnostic passes because profiling overhead can change performance. Keep profiling settings identical across arms when comparing profiles; do not mix profiled and unprofiled primary throughput measurements.

The randomized block—not an individual tick, packet, or sample within one process—is the independent process-level repetition unit. Pair candidate and baseline observations within a workload and block. Keep different workloads separate. Report sample counts, missing/invalid reasons, medians, MAD, ranges, per-block paired changes, and uncertainty only when the sample size supports it. Do not claim causation from a small or noisy campaign.

A direct per-tick latency histogram (p50/p95/p99/maximum and threshold exceedances) and direct counters for AI decisions, redstone updates, and timed-interval chunk-generation events remain gaps.

## 6. Existing and candidate tools

The repository currently owns its scheduler, server adapter, pack-building path, validation, result schema, and paired analysis. It reuses maintained GitHub Actions for checkout, language/runtime setup, and artifact upload. No external Minecraft benchmark engine is currently integrated.

| Tool | Potential role | Current decision and caveat |
|---|---|---|
| [Mc-benchmark](https://github.com/rocky59487/Mc-benchmark) | General client/server scenarios, randomized runs, statistics, mod resolution, exports, Fabric/Paper adapters. | First external engine worth re-evaluating, but the inspected Fabric adapter targeted MC 1.21.1, not 26.3; hosted Actions behavior and license at the chosen revision must be rechecked. Not adopted. |
| [mc-bench](https://github.com/NONPLAYT/mc-bench) | Server setup, entity/chunk scenarios, bot load, per-tick metrics. | Paper-family focus; useful for workload design, not a drop-in Fabric runner. |
| [MCMark](https://github.com/Camawama/MCMark) | Warm-up, chunk/entity/item/redstone/fluid and client rendering scenarios. | Inspected version targeted Forge 1.20.1; reference only. |
| [swagbench-forge](https://github.com/swagsystems/swagbench-forge) | Deterministic dedicated-server workloads, subsystem timing and JSON reports. | Forge 1.18.2; reference only. |
| [mc-server-benchmark](https://github.com/Aero-Seira/mc-server-benchmark) | Experimental Fabric/vanilla server instrumentation for entities, blocks and chunks. | Inspected Fabric support targeted 1.21.1; inspect selectively, not a 26.3 integration. |
| [MC-Runtime-Test](https://github.com/headlesshq/mc-runtime-test) and [HeadlessMC](https://github.com/headlesshq/headlessmc) | Headless client launch and GameTest execution in CI. | Potential future functional/client automation; not server load generation or performance benchmarking. Verify current version support before use. |
| [Spark](https://spark.lucko.me/) | CPU, tick and memory diagnostics. | Profiler only; not a scheduler or workload generator. Verify the exact Fabric 26.3 build. |
| [Fabric Carpet](https://github.com/gnembon/fabric-carpet) | Repeatable world setup and server commands. | Workload utility; simulated entities do not replace real client sessions. Pin a compatible build and keep it common to all arms. |
| MineBench; [BenchBurner](https://modrinth.com/mod/benchburner/); [Prism Launcher](https://prismlauncher.org/) | Possible client benchmark, client telemetry and future local launcher context. | Interfaces, current version support, and CI suitability are not sufficiently verified for integration. |

Upstream tools should provide a capability when they demonstrably support the target version and environment. This repository should retain project-specific experiment definitions, constraints, reproducible campaign orchestration, provenance, validation, raw data, paired analysis, and validity reporting.

### Adoption gates

1. Inspect maintenance, dependencies, license, contribution model, and exact revision; pin a release or commit.
2. Prove exact Minecraft 26.3 + Fabric support and resolution of every required mod/dependency. Compatibility with another release is not evidence.
3. Run preflight and a short scenario on the intended GitHub-hosted runner.
4. Repeat identical configurations and inspect warm-up, variance, metadata, and failure handling.
5. Measure profiler/probe overhead and keep it consistent.
6. Prefer a pinned upstream dependency; fork only for essential changes and only when licensing permits.
7. Retire custom components only after the replacement is proven end to end.

## 7. Agent task procedure

- For code changes, inspect the implementation, schema/config, workflow, and tests that govern the affected path.
- For experiment changes, identify the hypothesis, workload, matched inputs, work unit, validity rules, and required artifact fields before scheduling runs.
- For result analysis, inspect raw records and invalid-run reasons; do not rely solely on a headline percentage or derived Markdown.
- For external tool/mod decisions, verify the exact Minecraft/Fabric/Java compatibility at the pinned version and record evidence.
- Keep observations, interpretations, hypotheses, and recommendations distinct.
- Label capabilities as implemented, measured, planned, candidate, or unverified. Never invent compatibility, metrics, artifacts, or successful executions.
- Run validation/tests after code changes and report exactly what passed. A unit-test pass is not a Minecraft benchmark pass.
