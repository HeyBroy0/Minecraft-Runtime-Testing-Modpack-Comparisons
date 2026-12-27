# Design decisions and discussion record

This file consolidates the consequential design choices recorded in merged pull requests. It is a decision index, not a substitute for implementation or task-specific protocols.

## Accepted decisions

1. **GitHub-hosted execution is the current benchmark platform.** Use ephemeral hosted runners for reproducible campaigns; local hardware, rendering, integrated-server, and client tests remain separate future test classes. The project does not claim hosted-runner measurements predict a local PC.
2. **Compare matched arms within one experimental session.** Use pinned baseline/candidate inputs and a common seeded world where applicable. Randomize arm order within blocks, run arms sequentially on one worker, and launch a fresh server process/state for every observation.
3. **Treat blocks as the independent repetition unit.** Preserve per-block pairs and raw observations; do not treat ticks or samples from one process as independent repetitions. Keep unlike workloads and separate campaigns on different host CPUs analytically distinct.
4. **Correctness gates precede performance interpretation.** Setup acknowledgements and expected work counts are required. Historical redstone observations failed because observer locations were unloaded; historical villager spread selection was ineffective even though the fixed-grid summons existed. The updated harness validates the actual setup instead of trusting command completion alone.
5. **Report what counters actually mean.** Derived MSPT from integer TPS is not a high-resolution timer. Requested/nominal work and persisted terrain-chunk deltas are not automatically direct event counters. JFR is optional and off for primary measurements to avoid profiling overhead.
6. **Keep generated packs/worlds off uploaded artifacts.** Upload measurement JSON, logs, schedule, host/build metadata, reports, and optional diagnostics—not Minecraft server binaries, modded packs, or generated worlds.
7. **Guardian authorization is a fail-closed, per-run gate.** Every workflow that can launch Minecraft must read the live MCRT_GUARDIAN_EULA_APPROVED repository variable and stop unless it is exactly true. The setting is not legal proof and must not be bypassed.
8. **AI push-dispatch is an execution API, not a documentation mechanism.** A fresh ai-dispatch/** branch plus the exact validated request file starts the existing workflow. Use it only after an explicit request to run a campaign; do not add extra files or modify code on that branch.

## Discussion / implementation provenance

- [PR #1 — GitHub-only benchmark readiness](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/1): pinned Fabric pack build, archive adapter, matched seeded world, artifacts, and guardian approval gate.
- [PR #2 — precise measurements and concurrent Gluon campaigns](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/2): four workloads, telemetry, paired analysis, reliability-study design, and the historical setup audit.
- [PR #3 — AI-accessible benchmark workflow dispatch](https://github.com/HeyBroy0/Minecraft-Runtime-Testing-Modpack-Comparisons/pull/3): validated push-request route for integrations that cannot invoke workflow_dispatch, retaining the existing approval gate.

The PR descriptions are the source for this summary. At review time, these PRs had no additional issue comments, submitted reviews, or inline review threads.
