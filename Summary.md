Existing Minecraft Benchmark Tooling: Evaluation and Proposed Architecture
Recommendation
Do not continue building infrastructure that already exists in the
Minecraft tooling ecosystem. The likely best approach is to combine
established Minecraft launch, benchmark, profiling, and workload tools
with a thin orchestration layer in this repository.

The repository should own the experiment definitions, test campaigns,
GitHub Actions coordination, result collection, and higher-level
analysis---not a second server launcher, benchmark engine, or metrics
system.

Before adopting any project, verify its current maintenance status,
license, exact Minecraft/Fabric compatibility, and behavior on
GitHub-hosted runners. Compatibility claims below reflect the evaluation
performed so far and are not guarantees of current support.
Candidate projects
1. Mc-benchmark --- strongest overall candidate
- Repository: https://github.com/rocky59487/Mc-benchmark
- Purpose: A controlled Minecraft performance benchmarking framework
  covering client and server scenarios.
- Relevant capabilities described by the project include scenario
  definitions, repeated and randomized/block runs, statistical
  analysis, mod resolution, headless execution, preflight checks,
  result export, and Fabric/Paper adapters.
- Why it matters: Its overall architecture is the closest match to the
  benchmark laboratory envisioned for this repository. It may
  eliminate the need to maintain our own benchmark runner, scenario
  engine, and statistics implementation.
- Caveats: The Fabric adapter inspected during the initial evaluation
  targeted Minecraft 1.21.1, not the project's desired Minecraft 26.3
  environment. The project appears experimental and has not yet been
  proven in our GitHub Actions environment. Its preflight checks and
  runtime assumptions need testing.
- Initial assessment: Evaluate first. Consider pinning it as a
  dependency, forking it, or reusing selected components only after a
  compatibility and CI proof of concept.
- License noted during initial inspection: Apache-2.0. Reconfirm the
  license and obligations against the exact revision before
  incorporating code.
2. mc-bench --- useful server workload and harness reference
- Repository: https://github.com/NONPLAYT/mc-bench
- Purpose: Minecraft server benchmarking, with server setup,
  repeatable workloads, bot-driven load, and per-tick performance
  measurements.
- Relevant capabilities: Entity and chunk-load scenarios, automated
  server setup, SoulFire CLI bot workloads, pinned build hashes, and
  metric collection.
- Caveat: The project was described as targeting Paper-family servers
  rather than Fabric. It is therefore not a direct solution for
  comparing Fabric server mods.
- Initial assessment: Use as a reference for workload design and
  server stress methodology, not as the primary Fabric benchmark
  engine.
3. MCMark --- useful standardized scenario ideas
- Repository: https://github.com/Camawama/MCMark
- Purpose: A benchmark mod intended to compare Minecraft mods and
  modpacks using a standardized suite.
- Relevant scenarios include warm-up, idle ticks, chunk generation,
  entity stress, item stress, redstone, fluids, and client rendering.
- Caveat: The version/platform inspected was Forge 1.20.1, not the
  target Fabric environment.
- Initial assessment: Reference its scenario catalogue and
  repeatability concepts; do not assume it can be used directly.
4. swagbench-forge --- useful measurement methodology
- Repository: https://github.com/swagsystems/swagbench-forge
- Purpose: A deterministic dedicated-server benchmark for Forge
  1.18.2.
- Relevant capabilities: Controlled workloads, tick and subsystem
  timing, JSON reports, and consideration of garbage collection and
  host pressure.
- Caveat: It targets an older Forge version and is not a drop-in
  Fabric solution.
- Initial assessment: Reference its measurement and reporting
  design, rather than adopting it wholesale.
5. mc-server-benchmark --- additional Fabric server reference
- Repository: https://github.com/Aero-Seira/mc-server-benchmark
- Purpose: An experimental Java server performance evaluation
  prototype.
- Relevant capabilities described include vanilla and Fabric server
  testing, entity and block-update workloads, chunk
  generation/storage/save tests, probe controls, and optional Java
  Flight Recorder use.
- Caveat: The inspected Fabric support targeted Minecraft 1.21.1 and
  the project is experimental.
- Initial assessment: Inspect selectively for workload isolation,
  instrumentation, and report design. Not yet a dependable foundation
  for the target version.
6. mc-runtime-test / HeadlessMC --- possible launch and CI building blocks
- Repository: https://github.com/headlesshq/mc-runtime-test
- HeadlessMC: https://github.com/headlesshq/headlessmc
- Purpose: Headless Minecraft client execution and automated game
  testing in CI.
- Relevant capabilities: The inspected action advertised Minecraft
  26.1--26.3 support across several mod loaders, including Fabric,
  using a headless environment.
- Caveat: This is primarily for client execution and GameTests, not a
  dedicated-server performance benchmark or load generator.
7. fabric-performance-benchmark-lab --- future client-side reference
- Repository:
  https://github.com/Sploosh4/fabric-performance-benchmark-lab
- Purpose: A Windows-oriented Minecraft client FPS and frame-time
  benchmarking workflow.
- Relevant capabilities: Frame-time measurement and
  control/candidate/control comparisons intended to detect performance
  drift.
- Caveat: It is focused on Windows client rendering and is not suited
  to Linux GitHub-hosted server benchmarks.
- Initial assessment: Keep as a reference for possible later local
  GPU/client testing, not the current server-side benchmark
  pipeline.
Proposed division of responsibilities
Existing tools should provide
- Minecraft/server installation and version resolution, where
  supported.
- Benchmark execution and scenario handling.
- Profiling and low-level metric collection.
- Headless client execution or automated game tests, if needed.
This repository should provide
- A curated catalogue of Fabric mod configurations and compatibility
  constraints.
- Experiment definitions and test campaign scheduling.
- A thin GitHub Actions workflow to invoke the selected benchmark
  tool.
- Runner/environment metadata capture, including CPU, memory,
  operating system, Java version, and relevant runtime details.
- Reproducible world snapshots and configuration inputs.
- Result storage, comparison, and project-specific analysis.
- Documentation of test validity, limitations, and decisions.
Avoid duplicating upstream features unless a specific, verified gap
prevents the project from meeting its requirements.
Evaluation plan before adoption
1. Inspect the upstream project and license. Pin an exact commit or
   release; review its dependencies, maintenance activity, license, and
   contribution model.
2. Verify target compatibility. Establish whether the benchmark
   tool can launch the required Minecraft 26.3 Fabric server and
   resolve the actual candidate mods. Do not infer compatibility from
   support for another Minecraft version.
3. Run a minimal GitHub Actions proof of concept. Test the upstream
   preflight checks and a single short server scenario on the intended
   hosted runner. Confirm that the environment is not rejected and that
   the run completes.
4. Check repeatability. Run the same configuration repeatedly and
   inspect variance, warm-up behavior, host metadata, and whether
   results are marked inconclusive when noise is excessive.
5. Check instrumentation overhead. Determine whether probes and
   profilers materially affect the measured workload; keep
   instrumentation consistent between configurations.
6. Compare integration options. Prefer, in order: use upstream as a
   pinned dependency; maintain a small fork if essential changes are
   needed; reuse individual components only where integration is
   simpler and licensing permits.
7. Retire redundant scaffolding. Once a proven upstream path
   exists, remove or stop extending custom launcher, benchmark-runner,
   and metrics code that duplicates it.
Current decision
Mc-benchmark is the first candidate to evaluate, but it is not yet
approved for adoption. Its apparent Fabric version mismatch and
unverified GitHub Actions behavior are gating issues.

The other projects are supporting references: mc-bench for server
workload ideas, MCMark and swagbench-forge for scenario and measurement
methodology, mc-server-benchmark for experimental Fabric instrumentation
patterns, HeadlessMC/mc-runtime-test for headless execution, and spark
for diagnosis.

No actual Minecraft 26.3 benchmark has been completed as part of this
evaluation. Existing repository validation only confirms that the
current scaffold's Python tests and workflow validation pass; it does
not validate the upstream tools or a real Minecraft benchmark run.
- Initial assessment: Evaluate for version management, headless
  client tests, or automated compatibility checks if those become
  part of the project. It does not replace server benchmarking.
